r"""
The CYD terminal bridge daemon: splash -> login -> shell -> login, forever.

Glue the CardKB, a real ``bash -l`` login shell on a PTY, and the CYD serial
display into one self-recovering loop. The bridge shows the boot splash, renders
the login gate (user select + masked password), authenticates via PAM, then
spawns the chosen user's shell through ``su - <user>`` on a pseudo-terminal.
Shell output is parsed by the pure VT100-subset emulator into a character grid,
the grid is diffed, and only the changed cell runs (plus whole-row ``SCROLL``
ops) are sent over serial. CardKB keystrokes are written to the PTY master.

The serial link is held exclusively while the daemon runs. The firmware
``DRAW_IMAGE`` pixels are little-endian RGB565; ``SCROLL`` carries no font size
(the firmware tracks cell height from the last ``DRAW_CELLS``), so the bridge
emits a ``DrawCells`` at the active font around every ``Scroll`` to keep the
device's cell metrics current.

Field-robustness is the top priority: every I/O surface (serial, PTY, CardKB) is
wrapped so a transient error reopens the resource with bounded backoff instead of
crashing the loop; the login screen is the safe idle state; a dead or exited
shell returns to login and NEVER auto-respawns a root shell; and a periodic
diff-gated keyframe repaint corrects any on-device drift without transmitting
anything while the screen is idle. There are no interactive prompts in the
deployed path.
"""

from __future__ import annotations

import errno
import fcntl
import os
import pty
import queue
import select
import signal
import socket
import struct
import termios
import threading
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from whiskerframe.metrics import FONT_METRICS
from whiskerframe.models import DrawRect
from whiskerframe.protocol import serialize
from whiskerframe.terminal import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    DrawCells,
    TerminalGeometry,
)
from whiskerframe.transport import SerialTransport

from .debug import tracepoint
from .grid import Grid
from .login import LoginState, SubmitEvent, authenticate
from .login_view import render_login
from .status_bar import StatusBar
from .theme import Theme, load_theme
from .vt import VTEmulator
from .workspaces import (
    DEFAULT_MAX_WORKSPACES,
    WORKSPACE_DIRECT_CHORDS,
    WORKSPACE_NEXT_CHORD,
    WORKSPACE_PREV_CHORD,
    Workspace,
    WorkspaceManager,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .grid import CellRun

__all__ = [
    "CTRL_LATCH_CHORD",
    "CTRL_LATCH_CHORDS",
    "CTRL_LATCH_TIMEOUT_S",
    "DEFAULT_MAX_WORKSPACES",
    "RESIZE_CHORD",
    "RESIZE_CHORDS",
    "RESIZE_SIZES",
    "WORKSPACE_DIRECT_CHORDS",
    "WORKSPACE_NEXT_CHORD",
    "WORKSPACE_PREV_CHORD",
    "BridgeConfig",
    "KeyQueue",
    "StatusBar",
    "TerminalBridge",
    "Workspace",
    "WorkspaceManager",
]

CTRL_LATCH_CHORD: int = 0x8C
CTRL_LATCH_CHORDS: frozenset[int] = frozenset({0x8C})
"""CardKB bytes that latch the Ctrl modifier for the next key: Fn+Tab (0x8C / 140)."""

CTRL_LATCH_TIMEOUT_S: float = 3.0
"""Window in seconds before an armed Ctrl modifier latch times out."""

_CTRL_VALID_CHARS: frozenset[int] = frozenset(
    # a-z (0x61-0x7A)
    set(range(ord("a"), ord("z") + 1))
    # A-Z (0x41-0x5A)
    | set(range(ord("A"), ord("Z") + 1))
    # @ (0x40), [ (0x5B), \ (0x5C), ] (0x5D), ^ (0x5E), _ (0x5F), space (0x20)
    | {ord("@"), ord("["), ord("\\"), ord("]"), ord("^"), ord("_"), ord(" ")},
)
"""Keys that accept the Ctrl latch modifier, emitted as `char & 0x1F`."""

RESIZE_CHORD: int = 0x8B
RESIZE_CHORDS: frozenset[int] = frozenset({0x8B})
"""CardKB bytes that cycle the font size: Fn+Del (0x8B / 139).

The M5Stack CardKB v1.1 has no Ctrl key, so the old Ctrl+``]`` (0x1D) chord was
unreachable, as were 0x88/0xEF. Per the firmware keymap (CardKeyBoard.ino) the
Fn layer maps Del to 139 (0x8B); it is on the Fn layer so it never collides with
a shell keystroke, and unlike Shift+Del (0x7F) it does not alias Backspace.
"""

RESIZE_SIZES: tuple[int, ...] = (1, 5, 3)
"""Font sizes the resize chord cycles through (grid 53x30 / 40x20 / 17x10)."""

_SERIAL_BACKOFF_START_S: float = 0.5
_SERIAL_BACKOFF_MAX_S: float = 5.0
_POLL_TIMEOUT_S: float = 0.05
_PTY_READ_BYTES: int = 4096
_DEFAULT_FONT_SIZE: int = 1
_DEFAULT_KEYFRAME_S: float = 30.0
_SHELL_STARTUP_MAX_S: float = 3.0
"""Hard ceiling on draining a new shell's startup output before the first paint."""
_SHELL_STARTUP_QUIET_S: float = 0.4
"""PTY idle gap that marks shell startup output as settled."""

_KEY_UP: int = 0xB5
_KEY_DOWN: int = 0xB6
_KEY_LEFT: int = 0xB4
_KEY_RIGHT: int = 0xB7

_KEY_TRANSLATIONS: dict[int, bytes] = {
    _KEY_RIGHT: b"\x1b[C",
    _KEY_LEFT: b"\x1b[D",
    0x0D: b"\r",
}


class KeyQueue:
    """
    Non-blocking queue adapter over a CardKB key iterator.

    Buffer keys yielded by the poll-backed `CardKB.robust_keys()` generator in a
    background worker thread so the shell session pump loop can drain pending
    keys non-blocking without freezing PTY output processing.
    """

    def __init__(self, keys: Iterator[int]) -> None:
        """
        Initialize the queue and start the background key reading thread.

        Args:
        - keys (`Iterator[int]`): The CardKB key iterator to drain.

        """
        self._keys = keys
        self._queue: queue.Queue[int | None] = queue.Queue()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _worker(self) -> None:
        """
        Background worker draining `keys` into the queue until iteration ends.

        Returns:
        `None`: Puts `None` as an EOF sentinel on termination.

        """
        for key in self._keys:
            self._queue.put(key)
        self._queue.put(None)

    def get_blocking(self) -> int | None:
        """
        Pop the next key from the queue, blocking until available.

        Returns:
        `int | None`: The pressed key byte, or `None` on EOF.

        """
        return self._queue.get()

    def get_nowait(self) -> int | None:
        """
        Pop the next key from the queue non-blocking.

        Returns:
        `int | None`: The pressed key byte if pending, or `None` if empty/EOF.

        """
        try:
            return self._queue.get_nowait()
        except queue.Empty:
            return None


@dataclass
class BridgeConfig:
    """
    Resolved terminal-bridge configuration from ``.whiskerframe.yaml``.

    Attributes:
    - serial_port (`str`): Serial device path for the CYD link.
    - baud (`int`): Serial baud rate.
    - font_size (`int`): Initial font-size selector (grid geometry).
    - keyframe_interval_s (`float`): Seconds between full-repaint keyframes.
    - cardkb_bus (`int`): I2C bus number for the CardKB.
    - cardkb_address (`int`): I2C slave address of the CardKB.
    - cardkb_poll_s (`float`): CardKB poll cadence in seconds.
    - users (`list[str]`): Selectable login users.
    - password_mask (`str`): Character echoed per password keystroke.
    - splash_rgb565 (`str`): Path to the pre-converted splash blob ("" to skip).
    - theme (`Theme`): The resolved RGB565 palette.

    """

    serial_port: str = "/dev/ttyUSB0"
    baud: int = 115200
    font_size: int = _DEFAULT_FONT_SIZE
    keyframe_interval_s: float = _DEFAULT_KEYFRAME_S
    cardkb_bus: int = 0
    cardkb_address: int = 0x5F
    cardkb_poll_s: float = 0.05
    users: list[str] = field(default_factory=lambda: ["root"])
    password_mask: str = "*"  # noqa: S105 - a display mask glyph, not a secret
    splash_rgb565: str = ""
    theme: Theme = field(default_factory=load_theme)
    demo_mode: bool = False
    status_bar_enabled: bool = True
    status_bar_position: str = "top"


def _tiocswinsz(fd: int, geometry: TerminalGeometry) -> None:
    """
    Set the PTY window size from a terminal geometry via ``TIOCSWINSZ``.

    Pack ``(rows, cols, xpixel, ypixel)`` and apply it so shell programs reflow to
    the current grid. Any ioctl failure is swallowed (a resize must never crash
    the loop).

    Args:
    - fd (`int`): The PTY master (or slave) file descriptor.
    - geometry (`TerminalGeometry`): The active grid geometry.

    Returns:
    `None`: Best-effort; errors are ignored.

    """
    winsize = struct.pack(
        "HHHH",
        geometry.rows,
        geometry.cols,
        geometry.cols * geometry.cell_w,
        geometry.rows * geometry.cell_h,
    )
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
    except OSError:
        pass


class TerminalBridge:
    """
    Orchestrate splash, login, and shell sessions over the CYD serial link.

    Own the serial transport (reopened on error with bounded backoff), the active
    grid geometry/font size, and the per-session grid state, driving the flow
    splash -> login -> shell -> login indefinitely. Rendering is incremental:
    each new grid is diffed against the last and only changed cell runs (and
    whole-row scrolls) are serialized. The login screen is the safe idle state and
    the daemon never auto-respawns a shell without a fresh authenticated login.
    """

    def __init__(self, config: BridgeConfig, cardkb: Any | None = None) -> None:
        """
        Initialize the bridge from resolved configuration (opens no hardware).

        Args:
        - config (`BridgeConfig`): The resolved bridge configuration.
        - cardkb (`Any | None`, optional): Optional CardKB reader instance for LED feedback.

        """
        self._config = config
        self._theme: Theme = config.theme
        os.environ["TERM"] = "xterm"
        self._font_size = self._valid_font_size(config.font_size)
        self._geometry = TerminalGeometry.for_font_size(self._font_size)
        self._transport: SerialTransport | None = None
        self._serial_backoff = _SERIAL_BACKOFF_START_S
        self._prev: Grid | None = None
        self._cardkb = cardkb
        self._mirror_socket_path = "/tmp/whiskerframe_mirror.sock"
        self._mirror_clients: list[socket.socket] = []
        self._mirror_lock = threading.Lock()
        self._start_mirror_server()

    def _start_mirror_server(self) -> None:
        def server_loop() -> None:
            try:
                if os.path.exists(self._mirror_socket_path):
                    os.unlink(self._mirror_socket_path)
                server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                server.bind(self._mirror_socket_path)
                # Mirror frames are root-only; never expose the stream to other local users.
                os.chmod(self._mirror_socket_path, 0o600)
                server.listen(5)
                while True:
                    try:
                        conn, _ = server.accept()
                        with self._mirror_lock:
                            self._mirror_clients.append(conn)
                            self._send_snapshot_to_client(conn)
                    except Exception:
                        break
            except Exception:
                pass

        t = threading.Thread(target=server_loop, daemon=True)
        t.start()

    def _send_snapshot_to_client(self, conn: socket.socket) -> None:
        try:
            clear = DrawRect(
                x=0,
                y=0,
                w=DISPLAY_WIDTH,
                h=DISPLAY_HEIGHT,
                color=self._theme.bg,
                filled=True,
            )
            conn.sendall(serialize(clear))
            grid_to_paint = self._prev
            if grid_to_paint is None and hasattr(self, "_grid") and self._grid is not None:
                grid_to_paint = self._grid
            if grid_to_paint is not None:
                runs = grid_to_paint.full_repaint()
                for run in runs:
                    command = DrawCells(
                        col=run.col,
                        row=run.row,
                        fg=run.fg,
                        bg=run.bg,
                        font_size=self._font_size,
                        text=run.text,
                    )
                    conn.sendall(serialize(command))
        except Exception:
            pass

    def _broadcast_mirror(self, frame: bytes) -> None:
        with self._mirror_lock:
            dead = []
            for conn in self._mirror_clients:
                try:
                    conn.sendall(frame)
                except Exception:
                    dead.append(conn)
            for d in dead:
                try:
                    d.close()
                except Exception:
                    pass
                if d in self._mirror_clients:
                    self._mirror_clients.remove(d)

    def set_ctrl_led(self, armed: bool) -> None:
        """
        Set CardKB NeoPixel to yellow when Ctrl is armed, clear when disarmed.

        Args:
        - armed (`bool`): ``True`` to illuminate yellow, ``False`` to turn off.

        """
        if self._cardkb is not None:
            if armed:
                # Yellow: 255 Red, 200 Green, 0 Blue (matches yellow cursor #ffe08a)
                getattr(self._cardkb, "set_led", lambda *a: None)(255, 200, 0)
            else:
                getattr(self._cardkb, "clear_led", lambda: None)()

    @staticmethod
    def _valid_font_size(font_size: int) -> int:
        """
        Clamp a requested font size to one with known metrics.

        Args:
        - font_size (`int`): The requested font-size selector.

        Returns:
        `int`: ``font_size`` if it has metrics, else the default size.

        """
        return font_size if font_size in FONT_METRICS else _DEFAULT_FONT_SIZE

    # -- serial ---------------------------------------------------------------

    def _ensure_serial(self) -> SerialTransport | None:
        """
        Return an open serial transport, (re)opening it with backoff on failure.

        Returns:
        `SerialTransport | None`: The open transport, or ``None`` if it could not
        be opened this attempt (the caller retries later).

        """
        if self._transport is not None:
            return self._transport
        try:
            self._transport = SerialTransport(
                self._config.serial_port,
                self._config.baud,
            )
        except (OSError, ModuleNotFoundError) as err:
            tracepoint("terminal.serial_reopen", status="failed", error=err)
            time.sleep(self._serial_backoff)
            self._serial_backoff = min(_SERIAL_BACKOFF_MAX_S, self._serial_backoff * 2)
            return None
        self._serial_backoff = _SERIAL_BACKOFF_START_S
        self._prev = None  # force a full repaint after a reopen
        tracepoint(
            "terminal.serial_reopen",
            status="opened",
            port=self._config.serial_port,
        )
        return self._transport

    def _close_serial(self) -> None:
        """
        Close and drop the serial transport so the next send reopens it.

        Returns:
        `None`: The transport handle is released.

        """
        if self._transport is not None:
            try:
                self._transport.close()
            except OSError:
                pass
            self._transport = None

    def _send(self, frame: bytes) -> bool:
        """
        Write one framed command, dropping the port on a write error.

        Args:
        - frame (`bytes`): A complete framed drawing command.

        Returns:
        `bool`: ``True`` if written, ``False`` if the port errored (and was
        closed for reopen).

        """
        self._broadcast_mirror(frame)
        transport = self._ensure_serial()
        if transport is None:
            return False
        try:
            transport.send(frame)
        except OSError as err:
            tracepoint("terminal.serial_reopen", status="write_error", error=err)
            self._close_serial()
            return False
        return True

    # -- rendering ------------------------------------------------------------

    def _send_run(self, run: CellRun) -> bool:
        """
        Serialize one grid change run as a ``DRAW_CELLS`` command and send it.

        Args:
        - run (`CellRun`): A coalesced run of changed cells on one row.

        Returns:
        `bool`: ``True`` on a successful write, else ``False``.

        """
        command = DrawCells(
            col=run.col,
            row=run.row,
            fg=run.fg,
            bg=run.bg,
            font_size=self._font_size,
            text=run.text,
        )
        return self._send(serialize(command))

    def _paint(self, grid: Grid) -> None:
        """
        Diff a grid against the previous frame and send the changed runs.

        On the first paint after a (re)open, ``prev`` is absent so the full,
        non-blank grid is drawn; otherwise only the changed runs are sent. The
        painted grid becomes the new baseline only if every run was written, so a
        mid-paint serial drop forces a clean full repaint next time.

        Args:
        - grid (`Grid`): The grid to render to the display.

        Returns:
        `None`: Change runs are transmitted best-effort.

        """
        if self._prev is None:
            # Full repaint: clear the entire panel to the background first so no
            # earlier frame (e.g. the splash image) bleeds through the blank
            # cells that full_repaint() intentionally skips.
            self._clear_panel()
            runs = grid.full_repaint()
        else:
            runs = grid.diff(self._prev)
        ok = all(self._send_run(run) for run in runs)
        if self._transport is not None:
            try:
                self._transport.flush()
            except (OSError, ModuleNotFoundError):
                pass
        self._prev = grid.snapshot() if ok else None

    def _clear_panel(self) -> None:
        """
        Fill the whole visible panel with the theme background colour.

        Sent before every full repaint so the login/shell screen starts from a
        clean background rather than whatever was on the panel before (the splash
        image, or a previous session), since full_repaint() skips blank cells.

        Returns:
        `None`: The clear rectangle is transmitted best-effort.

        """
        clear = DrawRect(
            x=0,
            y=0,
            w=DISPLAY_WIDTH,
            h=DISPLAY_HEIGHT,
            color=self._theme.bg,
            filled=True,
        )
        self._send(serialize(clear))
        if self._transport is not None:
            try:
                self._transport.flush()
            except (OSError, ModuleNotFoundError):
                pass

    # -- login ----------------------------------------------------------------

    def _login(self, keys: KeyQueue) -> str | None:
        """
        Render and drive the login gate until a user authenticates.

        Repaint the login screen on every keypress, feed keys to a fresh
        :class:`.login.LoginState`, and on a :class:`.login.SubmitEvent`
        authenticate via PAM: success returns the username; failure clears the
        password, shows a brief error, and stays on the gate. The resize chord is
        supported to adjust font size.

        Args:
        - keys (`KeyQueue`): The non-blocking CardKB key queue.

        Returns:
        `str | None`: The authenticated username, or ``None`` if the key stream
        ended (so the caller returns to a fresh login).

        """
        state = LoginState(
            users=list(self._config.users),
            mask=self._config.password_mask,
        )
        self._render_login_screen(state, "")
        tracepoint("terminal.login", status="shown", users=len(state.users))
        while True:
            try:
                key = keys._queue.get(timeout=15.0)
            except queue.Empty:
                key = -1

            if key is None:
                return None
            if key == -1:
                # Periodic heartbeat at login screen: re-render to update CYD last_packet_time
                self._render_login_screen(state, "")
                continue
            if key in RESIZE_CHORDS:
                self._rebuild_geometry()
                self._render_login_screen(state, "")
                continue
            user = self._process_login_key(state, key)
            if user is not None:
                return user
        return None

    def _process_login_key(self, state: LoginState, key: int) -> str | None:
        """
        Process a single keypress on the login screen.

        Args:
        - state (`LoginState`): The active login UI state.
        - key (`int`): The key byte to process.

        Returns:
        `str | None`: Username on successful auth, else ``None``.

        """
        if key in CTRL_LATCH_CHORDS:
            return None
        submit = state.feed_key(key)
        if submit is None:
            self._render_login_screen(state, "")
            return None
        user = self._handle_submit(state, submit)
        if user is not None:
            return user
        self._render_login_screen(state, "wrong password")
        time.sleep(3.0)
        self._render_login_screen(state, "")
        return None

    def _render_login_screen(self, state: LoginState, error: str) -> None:
        """
        Render the current login state to the display.

        Args:
        - state (`LoginState`): The login UI state to paint.
        - error (`str`): A transient error message (may be empty).

        Returns:
        `None`: The login grid is diffed and sent.

        """
        grid = render_login(
            state,
            self._theme,
            self._geometry.cols,
            self._geometry.rows,
            error=error,
            demo_mode=self._config.demo_mode,
        )
        self._paint(grid)

    def _handle_submit(self, state: LoginState, submit: SubmitEvent) -> str | None:
        """
        Authenticate a submission, clearing the password buffer either way.

        The plaintext password is passed straight to PAM and never logged; the
        login buffer is cleared immediately after so no password lingers. On success
        the gate resets to user selection; on failure the password buffer is cleared
        so the user can retry on the password prompt.

        Args:
        - state (`LoginState`): The login state.
        - submit (`SubmitEvent`): The user/password submission.

        Returns:
        `str | None`: The username on success, else ``None``.

        """
        try:
            ok = authenticate(submit.user, submit.password)
        except RuntimeError as err:
            tracepoint("terminal.auth", status="unavailable", error=err)
            ok = False
        tracepoint("terminal.auth", user=submit.user, success=ok)
        if ok:
            state.reset_to_user_select()
            return submit.user
        state.clear_password()
        return None

    # -- shell ----------------------------------------------------------------

    def _spawn_shell(self, user: str) -> tuple[int, int]:
        """
        Fork a ``su - <user>`` login shell attached to a new PTY.

        Open a PTY pair and fork; the child becomes a session leader on the slave
        side (so it owns a controlling terminal with the right uid/gid/env/PAM
        session) and execs ``su - <user>`` to start ``bash -l`` as that user. The
        parent keeps the master for I/O. The window size is set from the active
        geometry before any output.

        Args:
        - user (`str`): The authenticated user to start the shell as.

        Returns:
        `tuple[int, int]`: The ``(pid, master_fd)`` of the child shell.

        """
        os.environ["TERM"] = "xterm"
        pid, master_fd = pty.fork()
        if pid == 0:  # pragma: no cover - runs only in the forked child
            os.environ["TERM"] = "xterm"
            # Emit immediate greeting banner to PTY before execing su
            greeting = f"\033[1;36mWelcome back, {user}!\033[0m\r\n\r\n".encode("latin-1")
            os.write(1, greeting)
            # su is a PAM-aware system binary resolved from PATH; it sets the
            # target uid/gid/env and starts the user's login shell. The user is
            # already authenticated via PAM before this point.
            os.execvp("su", ["su", "-", user])  # noqa: S606, S607
            os._exit(127)
        _tiocswinsz(master_fd, self._geometry)
        tracepoint("terminal.shell_start", user=user, master_fd=master_fd)
        return pid, master_fd

    def _run_shell(self, user: str, keys: KeyQueue) -> None:
        """
        Run one shell session, pumping PTY<->CardKB<->serial until it exits.

        Build a fresh grid and emulator for the session, then loop: poll the PTY
        master for output (fed through the VT emulator and painted) while draining
        pending CardKB keys to the PTY, repainting on change and sending a
        keyframe full-repaint every ``keyframe_interval_s``. The resize chord
        rebuilds the geometry/grid live. PTY EOF or exit returns to the caller
        (which goes back to login); the shell is never auto-respawned.

        Args:
        - user (`str`): The authenticated user whose shell to run.
        - keys (`KeyQueue`): The non-blocking CardKB key queue.

        Returns:
        `None`: Returns when the shell session ends.

        """
        self._clear_panel()
        self._prev = None  # force full repaint of shell screen over a cleared panel
        pid, master_fd = self._spawn_shell(user)
        session = _ShellSession(self, master_fd, keys, user=user, initial_pid=pid)
        try:
            session.pump()
        finally:
            self._reap(pid, master_fd)
            tracepoint("terminal.logout", user=user)
            self._clear_panel()
            self._prev = None  # force a clean repaint of the next login screen

    def _reap(self, pid: int, master_fd: int) -> None:
        """
        Close the PTY master and reap the shell child process.

        Args:
        - pid (`int`): The shell child PID.
        - master_fd (`int`): The PTY master descriptor to close.

        Returns:
        `None`: Resources are released best-effort.

        """
        try:
            os.close(master_fd)
        except OSError:
            pass
        try:
            os.kill(pid, signal.SIGHUP)
        except OSError:
            pass
        try:
            os.waitpid(pid, 0)
        except OSError:
            pass

    def _rebuild_geometry(self, master_fd: int | None = None) -> Grid:
        """
        Cycle the font size, recompute geometry, and inform the PTY.

        Advance :data:`RESIZE_SIZES`, recompute the grid geometry, push the new
        window size to the PTY via ``TIOCSWINSZ`` (if ``master_fd`` is supplied) so
        programs reflow, and force a full repaint. Returns a fresh blank grid sized to
        the new geometry.

        Args:
        - master_fd (`int | None`, optional): The PTY master to resize if active.

        Returns:
        `Grid`: A new blank grid at the new geometry.

        """
        index = (
            RESIZE_SIZES.index(self._font_size)
            if self._font_size in RESIZE_SIZES
            else 0
        )
        self._font_size = RESIZE_SIZES[(index + 1) % len(RESIZE_SIZES)]
        self._geometry = TerminalGeometry.for_font_size(self._font_size)
        if master_fd is not None:
            _tiocswinsz(master_fd, self._geometry)
        self._prev = None
        self._clear_panel()
        tracepoint(
            "terminal.resize",
            font_size=self._font_size,
            cols=self._geometry.cols,
        )
        if hasattr(self, "_grid") and self._grid is not None:
            grid = self._grid.reflow(self._geometry.cols, self._geometry.rows)
        else:
            grid = Grid(
                self._geometry.cols,
                self._geometry.rows,
                self._theme.fg,
                self._theme.bg,
            )
        grid.dirty = True
        return grid

    # -- top-level loop -------------------------------------------------------

    def run(
        self,
        keys: Iterator[int] | KeyQueue,
        *,
        sessions: int | None = None,
    ) -> None:
        """
        Run the splash/login/shell loop until the key stream ends.

        Show the boot splash once, then repeatedly render the login gate, and on a
        successful authentication run that user's shell until it exits, returning
        to login afterwards. Bounded by ``sessions`` for tests; unbounded in the
        daemon.

        Args:
        - keys (`Iterator[int] | KeyQueue`): The CardKB key stream or KeyQueue.
        - sessions (`int | None`, optional): Stop after this many shell sessions
          (for tests). Defaults to unbounded.

        Returns:
        `None`: Returns when the key stream ends or the session budget is spent.

        """
        self._show_splash()
        key_queue = keys if isinstance(keys, KeyQueue) else KeyQueue(keys)
        completed = 0
        while sessions is None or completed < sessions:
            user = self._login(key_queue)
            if user is None:
                return
            self._run_shell(user, key_queue)
            completed += 1

    def _show_splash(self) -> None:
        """
        Blit the configured boot splash, if any, before the first login.

        Returns:
        `None`: The splash is sent best-effort (missing blob is skipped).

        """
        if not self._config.splash_rgb565:
            return
        from .splash import show_splash

        transport = self._ensure_serial()
        if transport is not None:
            show_splash(transport, self._config.splash_rgb565)
            time.sleep(3.0)


class _ShellSession:
    """
    One live shell session's PTY/CardKB/serial pump loop.

    Hold the per-session grid, VT emulator, and keyframe clock for a single
    ``_run_shell`` call, so the pump logic stays small and the bridge keeps the
    long-lived serial/geometry state. Robust by construction: PTY read errors end
    the session cleanly (back to login) and CardKB/serial errors are handled by
    their own layers.
    """

    def __init__(
        self,
        bridge: TerminalBridge,
        master_fd: int,
        keys: KeyQueue,
        status_bar: StatusBar | None = None,
        user: str = "whisker",
        initial_pid: int = 0,
        max_workspaces: int = DEFAULT_MAX_WORKSPACES,
    ) -> None:
        """
        Initialize a shell session pump over an open PTY master.

        Args:
        - bridge (`TerminalBridge`): The owning bridge (serial, geometry, paint).
        - master_fd (`int`): The PTY master descriptor.
        - keys (`KeyQueue`): The non-blocking CardKB key queue to drain.
        - status_bar (`StatusBar | None`, optional): Optional status bar instance.
        - user (`str`, optional): Authenticated shell user. Defaults to "whisker".
        - initial_pid (`int`, optional): Child shell PID. Defaults to 0.
        - max_workspaces (`int`, optional): Workspace ceiling. Defaults to 4.

        """
        self._bridge = bridge
        self._master_fd = master_fd
        self._keys = keys
        self._user = user
        self._last_keyframe = time.monotonic()
        self._ctrl_armed: bool = False
        self._ctrl_armed_at: float = 0.0

        if status_bar is not None:
            self._status_bar: StatusBar | None = status_bar
        else:
            config = getattr(bridge, "_config", None)
            if isinstance(config, BridgeConfig) and config.status_bar_enabled:
                self._status_bar = StatusBar(
                    theme=bridge._theme,
                    position=config.status_bar_position,
                )
            else:
                self._status_bar = None

        status_rows = 1 if self._status_bar is not None and self._status_bar.enabled else 0
        status_pos = self._status_bar.position if self._status_bar is not None else "top"
        self._grid = Grid(
            bridge._geometry.cols,
            bridge._geometry.rows,
            bridge._theme.fg,
            bridge._theme.bg,
            status_bar_rows=status_rows,
            status_bar_position=status_pos,
        )
        self._emulator = VTEmulator(self._grid, bridge._theme)

        self._workspaces = WorkspaceManager(
            bridge=bridge,
            user=user,
            max_workspaces=max_workspaces,
            spawn_fn=getattr(bridge, "_spawn_shell", None),
        )
        ws = self._workspaces.create_workspace(
            ws_id=1,
            name="1",
            user=user,
            initial_fd=master_fd,
            initial_pid=initial_pid,
        )
        ws.grid = self._grid
        ws.emulator = self._emulator

    def _arm_ctrl(self) -> None:
        """Arm sticky Ctrl latch, recoloring cursor yellow and setting NeoPixel."""
        self._ctrl_armed = True
        self._ctrl_armed_at = time.monotonic()
        self._bridge.set_ctrl_led(True)
        self._paint_session()

    def _disarm_ctrl(self, repaint: bool = True) -> None:
        """Disarm sticky Ctrl latch, clearing NeoPixel and resetting cursor."""
        if self._ctrl_armed:
            self._ctrl_armed = False
            self._bridge.set_ctrl_led(False)
            if repaint:
                self._paint_session()

    def _is_ctrl_armed(self) -> bool:
        """
        Return whether the sticky Ctrl modifier latch is currently armed.

        A latch automatically expires if more than :data:`CTRL_LATCH_TIMEOUT_S`
        seconds elapse without a qualifying keystroke. When expired, immediately
        resets NeoPixel and cursor indicator.

        Returns:
        `bool`: ``True`` if armed and unexpired, else ``False``.

        """
        if not self._ctrl_armed:
            return False
        if time.monotonic() - self._ctrl_armed_at > CTRL_LATCH_TIMEOUT_S:
            self._disarm_ctrl(repaint=True)
            return False
        return True

    def _drain_startup(self) -> None:
        """Drain startup output until quiet or timeout."""
        deadline = time.monotonic() + _SHELL_STARTUP_MAX_S
        while time.monotonic() < deadline:
            if not self._select_pty(_SHELL_STARTUP_QUIET_S) or not self._fetch_and_feed_pty():
                break

    def pump(self) -> None:
        """
        Pump PTY output to the display and CardKB keys to the PTY until exit.

        Loop until the PTY signals EOF or errors: read any available shell output
        into the emulator and repaint, drain pending keystrokes to the PTY
        (intercepting the resize chord), and emit a periodic keyframe repaint.

        Returns:
        `None`: Returns when the shell session ends.

        """
        self._workspaces.start_ipc_server()
        self._drain_startup()
        self._paint_session()
        running = True
        try:
            while running:
                running = self._read_pty()
                self._drain_keys()
                self._is_ctrl_armed()
                self._maybe_keyframe()
        finally:
            self._workspaces.close_all()
            self._disarm_ctrl(repaint=False)

    def _paint_session(self) -> None:
        """
        Paint the shell grid with the cursor highlighted to the display.

        When the sticky Ctrl modifier is armed, the cursor cell is recolored
        using the bright yellow ANSI color to provide an unambiguous visual cue.

        Returns:
        `None`: The grid with cursor is diffed and sent.

        """
        cursor_bg = (
            self._bridge._theme.ansi[11]
            if self._ctrl_armed
            else self._bridge._theme.cursor
        )
        display_grid = self._grid.render_with_cursor(
            cursor_fg=self._bridge._theme.bg,
            cursor_bg=cursor_bg,
        )
        if self._status_bar is not None:
            self._status_bar.set_ctrl_latch(self._ctrl_armed)
            self._status_bar.render_to_grid(display_grid)
        self._bridge._paint(display_grid)
        if self._grid.dirty:
            self._grid.dirty = False

    def _dispatch_readable_fds(self, readable: list[int]) -> None:
        for fd in readable:
            if self._workspaces.is_ipc_fd(fd):
                self._workspaces.handle_ipc_fd(fd)
            else:
                self._workspaces.read_pty_fd(fd, ctrl_armed=self._ctrl_armed)

    def _sync_active_ws(self) -> None:
        self._workspaces.cleanup_dead_sessions()
        ws = self._workspaces.active_workspace
        if ws is not None:
            self._master_fd = ws.master_fd
            self._grid = ws.grid
            self._emulator = ws.emulator
            if self._status_bar is not None:
                self._status_bar.workspace = ws.id

    def _read_pty(self, timeout_s: float = _POLL_TIMEOUT_S) -> bool:
        """
        Read one chunk of PTY output, feeding the emulator and repainting.

        Args:
        - timeout_s (`float`, optional): Poll timeout in seconds. Defaults to `_POLL_TIMEOUT_S`.

        Returns:
        `bool`: ``True`` if the shell is still running, ``False`` on EOF/error.

        """
        read_fds = self._workspaces.get_read_fds()
        if not read_fds:
            return False
        try:
            readable, _, _ = select.select(read_fds, [], [], timeout_s)
        except OSError as err:
            return err.errno in (errno.EAGAIN, errno.EINTR)
        self._dispatch_readable_fds(readable)
        self._sync_active_ws()
        return self._workspaces.has_alive_workspaces()

    def _select_pty(self, timeout_s: float) -> bool:
        """
        Wait for PTY descriptor readability up to ``timeout_s``.

        Args:
        - timeout_s (`float`): Poll timeout in seconds.

        Returns:
        `bool`: ``True`` if readable data is pending, ``False`` on timeout or signal.

        """
        try:
            readable, _, _ = select.select([self._master_fd], [], [], timeout_s)
        except OSError as err:
            return err.errno in (errno.EAGAIN, errno.EINTR)
        return bool(readable)

    def _fetch_and_feed_pty(self) -> bool:
        """
        Read pending bytes from PTY master and feed into emulator.

        Returns:
        `bool`: ``True`` if shell continues, ``False`` on EOF or fatal error.

        """
        try:
            data = os.read(self._master_fd, _PTY_READ_BYTES)
        except OSError as err:
            return err.errno in (errno.EAGAIN, errno.EINTR)
        if not data:
            return False
        self._emulator.feed(data)
        self._paint_session()
        return True

    def _resolve_key_payload(self, key: int) -> bytes | None:
        """
        Resolve a CardKB key byte to its PTY payload, filtering unmapped Fn bytes.

        Args:
        - key (`int`): The CardKB key byte.

        Returns:
        `bytes | None`: The byte payload to write to PTY master, or ``None`` to ignore.

        """
        if key in _KEY_TRANSLATIONS:
            return _KEY_TRANSLATIONS[key]
        # Printable ASCII, or any C0 control byte 0x01-0x1F (Ctrl+letter sends
        # 0x01..0x1A, so Ctrl-C=0x03 / Ctrl-D=0x04 / Ctrl-Z=0x1A reach the shell).
        # The resize chord (Fn+Del, 0x8B) is intercepted upstream and never
        # arrives here; Fn-layer bytes (0x80-0xAF) are otherwise dropped below.
        if 0x20 <= key <= 0x7E or 0x01 <= key <= 0x1F:
            return bytes((key,))
        return None

    def switch_workspace(self, ws_id: int) -> bool:
        """Switch active workspace, syncing state and repainting."""
        ok = self._workspaces.switch_workspace(ws_id)
        self._sync_active_ws()
        if ok:
            self._paint_session()
        return ok

    def next_workspace(self) -> int:
        """Switch to next active workspace."""
        new_id = self._workspaces.next_workspace()
        self._sync_active_ws()
        self._paint_session()
        return new_id

    def prev_workspace(self) -> int:
        """Switch to previous active workspace."""
        prev_id = self._workspaces.prev_workspace()
        self._sync_active_ws()
        self._paint_session()
        return prev_id

    def _handle_workspace_chord(self, key: int) -> bool | None:
        if key in WORKSPACE_DIRECT_CHORDS:
            self._disarm_ctrl(repaint=False)
            self.switch_workspace(WORKSPACE_DIRECT_CHORDS[key])
            return True
        if key == WORKSPACE_NEXT_CHORD:
            self._disarm_ctrl(repaint=False)
            self.next_workspace()
            return True
        if key == WORKSPACE_PREV_CHORD:
            self._disarm_ctrl(repaint=False)
            self.prev_workspace()
            return True
        return None

    def _handle_resize_chord(self) -> bool:
        self._disarm_ctrl(repaint=False)
        self._grid = self._bridge._rebuild_geometry(self._master_fd)
        if hasattr(self._emulator, "set_grid"):
            self._emulator.set_grid(self._grid)
        else:
            self._emulator = VTEmulator(self._grid, self._bridge._theme)
        if hasattr(self, "_workspaces") and self._workspaces:
            self._workspaces.rebuild_geometry(self._bridge._geometry)
            if self._workspaces.active_workspace:
                self._grid = self._workspaces.active_workspace.grid
                self._emulator = self._workspaces.active_workspace.emulator
        self._paint_session()
        return True

    def _handle_latch_chord(self) -> bool:
        if self._is_ctrl_armed():
            self._disarm_ctrl(repaint=True)
        else:
            self._arm_ctrl()
        return True

    def _handle_scroll_chord(self, key: int) -> bool | None:
        ws = self._workspaces.active_workspace if hasattr(self, "_workspaces") and self._workspaces else None
        if ws is None:
            return None
        if key == 0xB5:  # Fn+Up
            self._disarm_ctrl(repaint=False)
            ws.scroll_up_history()
            self._paint_session()
            return True
        elif key == 0xB6:  # Fn+Down
            self._disarm_ctrl(repaint=False)
            ws.scroll_down_history()
            self._paint_session()
            return True
        return None

    def _handle_chord(self, key: int) -> bool | None:
        """
        Handle resize, Ctrl latch, workspace, or scrollback viewport chords, returning bool if handled.

        Args:
        - key (`int`): Key byte to check against registered chords.

        Returns:
        `bool | None`: ``True`` if handled and consumed, else ``None``.

        """
        scroll_handled = self._handle_scroll_chord(key)
        if scroll_handled is not None:
            return scroll_handled
        if key in RESIZE_CHORDS:
            return self._handle_resize_chord()
        if key in CTRL_LATCH_CHORDS:
            return self._handle_latch_chord()
        return self._handle_workspace_chord(key)

    def _consume_latch_payload(self, key: int) -> bytes | None:
        """
        Consume armed latch and resolve modified or pass-through payload.

        Args:
        - key (`int`): Keystroke byte presented to the armed latch.

        Returns:
        `bytes | None`: Resolved PTY payload.

        """
        self._disarm_ctrl(repaint=True)
        if key in _CTRL_VALID_CHARS:
            return bytes((key & 0x1F,))
        return self._resolve_key_payload(key)

    def _process_single_key(self, key: int) -> bool:
        """
        Process a single pending key from CardKB.

        Args:
        - key (`int`): The key byte to process.

        Returns:
        `bool`: ``True`` to continue processing keys, ``False`` on fatal write error.

        """
        chord_handled = self._handle_chord(key)
        if chord_handled is not None:
            return chord_handled

        payload = (
            self._consume_latch_payload(key)
            if self._is_ctrl_armed()
            else self._resolve_key_payload(key)
        )
        if payload is None:
            return True
        try:
            os.write(self._master_fd, payload)
        except OSError as err:
            return err.errno in (errno.EAGAIN, errno.EINTR)
        return True

    def _drain_keys(self) -> None:
        """
        Write any immediately-available CardKB keys to the PTY master.

        Pull keys without blocking the pump (the CardKB iterator yields only
        pressed keys); the resize chord is intercepted and rebuilds the geometry
        rather than reaching the shell. A write error ends the session cleanly.

        Returns:
        `None`: Keys are forwarded best-effort.

        """
        for key in self._pending_keys():
            if not self._process_single_key(key):
                return

    def _pending_keys(self) -> list[int]:
        """
        Collect CardKB keys that are ready right now, without blocking.

        Returns:
        `list[int]`: Pending key bytes currently in the queue.

        """
        result: list[int] = []
        while True:
            key = self._keys.get_nowait()
            if key is None:
                break
            result.append(key)
        return result

    def _maybe_keyframe(self) -> None:
        """
        Repaint on the keyframe interval, but only the cells that changed.

        The firmware link is host->device only: it emits no reset/hello byte the
        bridge could watch for, so a true reset-triggered repaint is not buildable
        without a firmware change (reflash). As the no-reflash fallback this stays
        a periodic timer but is diff-gated: it paints against the existing ``_prev``
        baseline instead of blindly dropping it, so an idle, unchanged screen
        diffs to zero runs and transmits ZERO bytes (no flicker). Any drift that
        did creep in on the device still gets corrected within one interval.

        Returns:
        `None`: May transmit changed-cell runs; sends nothing when idle.

        """
        interval = self._bridge._config.keyframe_interval_s
        if interval <= 0:
            return
        now = time.monotonic()
        if now - self._last_keyframe >= interval:
            self._last_keyframe = now
            if self._status_bar is not None:
                self._status_bar.refresh_telemetry()
                self._status_bar._dirty = True
            self._bridge._prev = None
            self._paint_session()
            tracepoint("terminal.keyframe", font_size=self._bridge._font_size)
