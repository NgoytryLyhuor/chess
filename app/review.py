"""Game review: move table, accuracy, blunder list and position replay."""

from __future__ import annotations

import math
import tkinter as tk

import chess

from app import coach, theme
from app.engine import eval_text, win_percent
from app.ui import BoardView, flat_button
from app.widgets import EvalBar, EvalGraph


def move_accuracy(win_loss: float) -> float:
    """Turn a loss of winning chances (0..100) into a 0..100 accuracy score."""
    win_loss = max(0.0, min(100.0, win_loss))
    value = 103.1668 * math.exp(-0.04354 * win_loss) - 3.1669
    return max(0.0, min(100.0, value))


def analyse_game(board: chess.Board, evals: dict[int, dict], human_color: bool) -> list[dict]:
    """Build one row per half-move. Missing evaluations simply leave blanks."""
    rows: list[dict] = []
    replay = chess.Board()
    for ply, move in enumerate(board.move_stack, start=1):
        before = replay.copy()
        san = before.san(move)
        mover = before.turn
        before_eval = evals.get(ply - 1)
        replay.push(move)
        after_eval = evals.get(ply)
        label = ""
        text = ""
        loss_cp = None
        win_loss = None
        accuracy = None
        best = None
        if before_eval and after_eval:
            try:
                label, text = coach.verdict(before, move, before_eval, after_eval, human_color)
            except Exception:
                label, text = "", ""
            cp_before = before_eval.get("cp", 0)
            cp_after = after_eval.get("cp", 0)
            loss_cp = (cp_before - cp_after) if mover == chess.WHITE else (cp_after - cp_before)
            loss_cp = max(0, int(loss_cp))
            white_before = win_percent(cp_before)
            white_after = win_percent(cp_after)
            win_loss = (
                white_before - white_after
                if mover == chess.WHITE
                else white_after - white_before
            )
            win_loss = max(0.0, win_loss)
            accuracy = move_accuracy(win_loss)
            best = before_eval.get("best")
        rows.append(
            {
                "ply": ply,
                "number": (ply + 1) // 2,
                "san": san,
                "uci": move.uci(),
                "move": move,
                "mover": mover,
                "is_human": mover == human_color,
                "board_before": before,
                "board_after": replay.copy(),
                "eval_before": before_eval,
                "eval_after": after_eval,
                "label": label,
                "text": text,
                "loss_cp": loss_cp,
                "win_loss": win_loss,
                "accuracy": accuracy,
                "best": best,
            }
        )
    return rows


def summarise(rows: list[dict], human_color: bool) -> dict:
    def side(color: bool) -> dict:
        own = [r for r in rows if r["mover"] == color]
        scored = [r["accuracy"] for r in own if r["accuracy"] is not None]
        counts = {name: 0 for name in theme.CLASS_COLORS}
        for row in own:
            if row["label"]:
                counts[row["label"]] = counts.get(row["label"], 0) + 1
        worse = [r for r in own if r["label"] in ("Mistake", "Blunder")]
        return {
            "moves": len(own),
            "accuracy": sum(scored) / len(scored) if scored else None,
            "counts": counts,
            "worse": worse,
        }

    return {
        "human": side(human_color),
        "bot": side(not human_color),
        "total": len(rows),
    }


class ReviewWindow(tk.Toplevel):
    def __init__(
        self,
        parent,
        board: chess.Board,
        evals: dict[int, dict],
        human_color: bool,
        bot: dict,
        worker,
        profile=None,
        on_practise=None,
        theme_name: str = "Green",
        result_text: str = "",
        engine_missing: bool = False,
        opening_name: str = "",
        opening_idea: str = "",
    ):
        super().__init__(parent)
        self.title("Game review")
        self.configure(bg=theme.BG)
        self.geometry("1180x760")
        self.minsize(860, 580)
        self.board = board.copy()
        self.evals = dict(evals)
        self.human_color = human_color
        self.bot = bot
        self.worker = worker
        self.profile = profile
        self.on_practise = on_practise
        self.theme_name = theme_name
        if profile is not None:
            self.piece_set = profile.setting("piece_set", "Classic")
            self.animate = bool(profile.setting("animations", True))
            self.animation_speed = profile.setting("animation_speed", "normal")
        else:
            self.piece_set = "Classic"
            self.animate = False
            self.animation_speed = "normal"
        self.result_text = result_text
        self.engine_missing = engine_missing
        self.opening_name = opening_name
        self.opening_idea = opening_idea
        self.closed = False
        self.rows = analyse_game(self.board, self.evals, human_color)
        self.stats = summarise(self.rows, human_color)
        self.selected_ply: int | None = None
        self._token_tags: set[str] = set()
        self._retrying = False
        self._fit_job = None
        self._build_ui()
        self._bind_keys()
        self.select(len(self.rows) if self.rows else 0)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill="both", expand=True, padx=14, pady=14)
        self._body = body
        body.bind("<Configure>", self._on_resize)

        left = tk.Frame(body, bg=theme.BG)
        left.pack(side="left", fill="y")

        board_row = tk.Frame(left, bg=theme.BG)
        board_row.pack()
        self.evalbar = EvalBar(board_row, width=16, height=theme.BOARD_PX)
        self.evalbar.pack(side="left", padx=(0, 8))

        self.board_view = BoardView(
            board_row, size=theme.BOARD_PX, theme_name=self.theme_name,
            interactive=False, piece_set=self.piece_set,
            animate=self.animate, animation_speed=self.animation_speed,
            on_move=self._on_retry_move,
        )
        self.board_view.flipped = self.human_color == chess.BLACK
        self.board_view.pack(side="left")

        nav = tk.Frame(left, bg=theme.BG)
        nav.pack(fill="x", pady=(8, 0))
        flat_button(nav, "|<", lambda: self.select(0), padx=9, pady=4).pack(side="left")
        flat_button(nav, "<", lambda: self._step(-1), padx=10, pady=4).pack(side="left", padx=4)
        flat_button(nav, ">", lambda: self._step(1), padx=10, pady=4).pack(side="left")
        flat_button(nav, ">|", lambda: self.select(len(self.rows)), padx=9, pady=4).pack(side="left", padx=4)
        flat_button(nav, "Flip", self._flip, padx=10, pady=4).pack(side="left", padx=(6, 0))
        self.retry_btn = flat_button(nav, "Retry move", self.retry_move, padx=10, pady=4)
        self.retry_btn.pack(side="right")
        self.best_btn = flat_button(nav, "Show best", self.show_best, padx=10, pady=4)
        self.best_btn.pack(side="right", padx=(0, 6))

        self.replay_note = tk.Label(
            left, text="", bg=theme.BG, fg=theme.MUTED,
            font=theme.FONT_SM, wraplength=theme.BOARD_PX, justify="left", anchor="w",
        )
        self.replay_note.pack(fill="x", pady=(6, 0))

        right = tk.Frame(body, bg=theme.PANEL)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        self._right = right

        header = tk.Frame(right, bg=theme.PANEL)
        header.pack(fill="x", padx=14, pady=(14, 4))
        tk.Label(
            header, text="Game review", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_TITLE,
        ).pack(side="left")
        tk.Label(
            header, text=self.result_text or "Unfinished game", bg=theme.PANEL,
            fg=theme.MUTED, font=theme.FONT_SM,
        ).pack(side="right")

        self.summary = tk.Label(
            right, text="", bg=theme.PANEL, fg=theme.TEXT,
            font=theme.FONT_SM, justify="left", anchor="w", wraplength=480,
        )
        self.summary.pack(fill="x", padx=14, pady=(0, 6))

        self.counts_frame = tk.Frame(right, bg=theme.PANEL)
        self.counts_frame.pack(fill="x", padx=14, pady=(0, 6))

        self.graph = EvalGraph(right, on_select=self.select, height=110)
        self.graph.pack(fill="x", padx=14, pady=(0, 8))

        table_frame = tk.Frame(right, bg=theme.PANEL)
        table_frame.pack(fill="both", expand=True, padx=14)
        self.table = tk.Text(
            table_frame, bg=theme.PANEL_2, fg=theme.TEXT, font=theme.FONT_MONO,
            relief="flat", wrap="none", padx=8, pady=6, state="disabled",
            cursor="arrow",
        )
        scroll = tk.Scrollbar(table_frame, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.note = tk.Text(
            right, height=7, bg=theme.PANEL_2, fg=theme.TEXT,
            font=theme.FONT_SM, relief="flat", wrap="word", padx=8, pady=6,
            state="disabled",
        )
        self.note.pack(fill="x", padx=14, pady=(8, 0))

        buttons = tk.Frame(right, bg=theme.PANEL)
        buttons.pack(fill="x", padx=14, pady=10)
        self.analyse_btn = flat_button(buttons, "Analyse game", self.analyse)
        self.analyse_btn.pack(side="left")
        self.practise_btn = flat_button(
            buttons, "Practise my mistakes", self.practise_mistakes, accent=True
        )
        self.practise_btn.pack(side="left", padx=8)
        flat_button(buttons, "Close", self.destroy).pack(side="right")

        self._populate_table()
        self._render_summary()

    # -------------------------------------------------------------- table
    def _clear_tokens(self) -> None:
        for tag in self._token_tags:
            try:
                self.table.tag_delete(tag)
            except tk.TclError:
                pass
        self._token_tags.clear()

    def _populate_table(self) -> None:
        self.table.config(state="normal")
        self.table.delete("1.0", "end")
        self._clear_tokens()
        header = f"{'#':>3}  {'White':<24}{'Black':<24}\n"
        self.table.insert("end", header, "head")
        self.table.tag_configure("head", foreground=theme.MUTED, font=theme.FONT_B)

        grouped: dict[int, dict] = {}
        for row in self.rows:
            grouped.setdefault(row["number"], {})[row["mover"]] = row

        for number in sorted(grouped):
            pair = grouped[number]
            self.table.insert("end", f"{number:>3}. ")
            for color in (chess.WHITE, chess.BLACK):
                row = pair.get(color)
                if not row:
                    self.table.insert("end", " " * 24)
                    continue
                tag = f"ply{row['ply']}"
                self._token_tags.add(tag)
                colour = theme.CLASS_COLORS.get(row["label"], theme.TEXT)
                icon = theme.CLASS_ICONS.get(row["label"], " ")
                text = f"{row['san']:<9}{icon} {row['label']:<11}"
                self.table.insert("end", text, tag)
                self.table.tag_configure(tag, foreground=colour)
                self.table.tag_bind(
                    tag, "<Button-1>", lambda _e, p=row["ply"]: self.select(p)
                )
                self.table.tag_bind(
                    tag, "<Enter>", lambda _e: self.table.config(cursor="hand2")
                )
                self.table.tag_bind(
                    tag, "<Leave>", lambda _e: self.table.config(cursor="arrow")
                )
            self.table.insert("end", "\n")
        self.table.config(state="disabled")
        self._render_graph()

    def _render_graph(self) -> None:
        points: list[float | None] = []
        start = self.evals.get(0)
        points.append(win_percent(start["cp"]) if start else None)
        for row in self.rows:
            evaluation = row.get("eval_after")
            points.append(
                win_percent(evaluation["cp"]) if evaluation else None
            )
        self.graph.set_values(points, self.selected_ply)

    def _bind_keys(self) -> None:
        self.bind("<Left>", lambda _e: self._step(-1))
        self.bind("<Right>", lambda _e: self._step(1))
        self.bind("<Home>", lambda _e: self.select(0))
        self.bind("<End>", lambda _e: self.select(len(self.rows)))
        self.bind("<Key-f>", lambda _e: self._flip())
        self.bind("<Key-F>", lambda _e: self._flip())

    def _on_resize(self, _event=None) -> None:
        if self._fit_job is not None:
            try:
                self.after_cancel(self._fit_job)
            except Exception:
                pass
        self._fit_job = self.after(40, self._fit_board)

    def _fit_board(self) -> None:
        self._fit_job = None
        if self.closed or not self._body.winfo_exists():
            return
        w = self._body.winfo_width() - 400 - 40
        h = self._body.winfo_height() - 80
        if w < 100 or h < 100:
            return
        size = max(320, min(w, h, 660))
        size -= size % 8
        if abs(size - self.board_view.size) >= 8:
            self.board_view.set_size(size)
            self.evalbar.configure(height=size)
            self.replay_note.configure(wraplength=size)
        if hasattr(self, "_right") and self._right.winfo_exists():
            rw = self._right.winfo_width()
            if rw > 120:
                self.summary.configure(wraplength=max(240, rw - 28))

    def _step(self, delta: int) -> None:
        cur = self.selected_ply if self.selected_ply is not None else len(self.rows)
        self.select(cur + delta)

    def _flip(self) -> None:
        self.board_view.flip()

    def _render_summary(self) -> None:
        human = self.stats["human"]
        bot = self.stats["bot"]
        you = "White" if self.human_color == chess.WHITE else "Black"
        acc_you = f"{human['accuracy']:.1f}%" if human["accuracy"] is not None else "-"
        acc_bot = f"{bot['accuracy']:.1f}%" if bot["accuracy"] is not None else "-"
        lines = [
            f"You ({you}) accuracy: {acc_you}   |   {self.bot['name']} ({self.bot['elo']}) accuracy: {acc_bot}"
        ]
        takeaways = coach.game_takeaways(
            self.rows, self.human_color, self.opening_name, self.opening_idea
        )
        if takeaways["opening"]:
            lines.append(f"Opening: {takeaways['opening']}")
        if takeaways["strengths"]:
            lines.append("Good: " + " ".join(takeaways["strengths"]))
        if takeaways["improvements"]:
            lines.append("Work on: " + " ".join(takeaways["improvements"]))
        elif not self.evals:
            lines.append("Click 'Analyse game' for full move-by-move coaching.")
        self.summary.config(text="\n".join(lines))
        self._render_counts(human["counts"])

    def _render_counts(self, counts: dict[str, int]) -> None:
        for child in self.counts_frame.winfo_children():
            child.destroy()
        for label in ("Best", "Good", "Inaccuracy", "Mistake", "Blunder"):
            colour = theme.CLASS_COLORS.get(label, theme.TEXT)
            icon = theme.CLASS_ICONS.get(label, "")
            count = counts.get(label, 0)
            pill = tk.Label(
                self.counts_frame,
                text=f"{icon} {label}: {count}",
                bg=theme.PANEL_2, fg=colour, font=theme.FONT_XS,
                padx=7, pady=2,
            )
            pill.pack(side="left", padx=(0, 6))

    def _update_evalbar(self, ev: dict | None) -> None:
        if ev is None:
            self.evalbar.set_value(50.0, "0.0", animate=False)
            return
        self.evalbar.set_value(
            win_percent(ev.get("cp", 0)),
            eval_text(ev.get("cp", 0), ev.get("mate")),
        )

    def select(self, ply: int) -> None:
        self._retrying = False
        self.board_view.set_interactive(False)
        if not self.rows:
            self.board_view.show(self.board, None)
            self._update_evalbar(self.evals.get(0))
            return
        ply = max(0, min(len(self.rows), ply))
        self.selected_ply = ply
        self.graph.set_selected(ply)
        if ply == 0:
            self.board_view.show(chess.Board(), None)
            self._update_evalbar(self.evals.get(0))
            self.replay_note.config(text="Starting position.")
            self._set_note("Starting position.")
            return
        row = self.rows[ply - 1]
        self.board_view.show(row["board_after"], row["move"])
        self._update_evalbar(row.get("eval_after"))

        best = row.get("best")
        if best is not None and row["label"] in ("Inaccuracy", "Mistake", "Blunder"):
            played_colour = theme.RED if row["label"] in ("Mistake", "Blunder") else theme.ORANGE
            self.board_view.arrow = (best.from_square, best.to_square, theme.GREEN)
            self.board_view._arrows = [(row["move"].from_square, row["move"].to_square, played_colour)]
            self.board_view.redraw()
            best_san = row["board_before"].san(best)
            self.replay_note.config(
                text=f"Green arrow: best move ({best_san})   |   Played: {row['san']} ({row['label']})"
            )
        else:
            self.replay_note.config(
                text=f"Move {row['number']}{'.' if row['mover'] == chess.WHITE else '...'} {row['san']}"
                + (f" ({row['label']})" if row["label"] else "")
            )

        pieces = "White" if row["mover"] == chess.WHITE else "Black"
        parts = [f"{row['number']}{'.' if row['mover'] == chess.WHITE else '...'} {row['san']} ({pieces})"]
        if row["label"]:
            parts.append(f"{row['label']}.")
        if row["text"]:
            parts.append(row["text"])
        if row["loss_cp"] is not None and row["label"] not in ("Best", "Good"):
            parts.append(f"Evaluation loss: {row['loss_cp'] / 100:.2f} pawns.")
        self._set_note(" ".join(parts))

    def show_best(self) -> None:
        if not self.rows or not self.selected_ply:
            return
        row = self.rows[self.selected_ply - 1]
        best = row.get("best")
        if best is None:
            self._set_note("Analyse the game first to see the engine's best move.")
            return
        after_best = row["board_before"].copy()
        after_best.push(best)
        best_san = row["board_before"].san(best)
        self._retrying = False
        self.board_view.set_interactive(False)
        self.board_view.show(after_best, best)
        self.board_view.arrow = (best.from_square, best.to_square, theme.GREEN)
        self.board_view.redraw()
        self.replay_note.config(text=f"Showing best move: {best_san}")
        self._set_note(f"Best move was {best_san}: {coach.describe(row['board_before'], best)}")

    def retry_move(self) -> None:
        if not self.rows or not self.selected_ply:
            return
        row = self.rows[self.selected_ply - 1]
        self._retrying = True
        self.board_view.human_color = row["mover"]
        self.board_view.show(row["board_before"], None)
        self.board_view.set_interactive(True)
        self.replay_note.config(text="Retry mode: play a better move on the board.")
        self._set_note(
            f"Try finding a better move for "
            f"{'White' if row['mover'] == chess.WHITE else 'Black'} instead of {row['san']}."
        )

    def _on_retry_move(self, frm: int, to: int, promotion=None) -> bool:
        if not self._retrying or not self.selected_ply:
            return False
        row = self.rows[self.selected_ply - 1]
        board_before = row["board_before"]
        options = [
            m for m in board_before.legal_moves
            if m.from_square == frm and m.to_square == to
        ]
        if not options:
            return False
        move = (
            next((m for m in options if m.promotion == promotion), options[0])
            if promotion is not None
            else next((m for m in options if m.promotion == chess.QUEEN), options[0])
        )
        self._retrying = False
        self.board_view.set_interactive(False)
        after = board_before.copy()
        after.push(move)
        san = board_before.san(move)
        self.board_view.show(after, move)
        best = row.get("best")
        if best is not None and move == best:
            self.board_view.arrow = (move.from_square, move.to_square, theme.GREEN)
            self.board_view.redraw()
            self._set_note(f"Great! {san} is the engine's best move. {coach.describe(board_before, move)}")
        elif best is not None:
            best_san = board_before.san(best)
            self.board_view.arrow = (best.from_square, best.to_square, theme.GREEN)
            self.board_view.redraw()
            self._set_note(
                f"You tried {san} ({coach.describe(board_before, move)}). "
                f"Engine prefers {best_san}."
            )
        else:
            self._set_note(f"You tried {san}. {coach.describe(board_before, move)}")
        return True

    def _set_note(self, text: str) -> None:
        self.note.config(state="normal")
        self.note.delete("1.0", "end")
        self.note.insert("end", text)
        self.note.config(state="disabled")

    # ------------------------------------------------------------ actions
    def analyse(self) -> None:
        if self.engine_missing or self.worker is None:
            self._set_note("The engine is not available, so only positions already evaluated can be scored.")
            return
        if not self.rows:
            return
        self.analyse_btn.config(state="disabled", text="Analysing...")
        self._set_note("Analysing every position at depth 12. This can take a few seconds.")
        board = self.board.copy()

        def job(engine):
            work = chess.Board()
            out = {0: engine.analyse(work, depth=12)}
            for move in board.move_stack:
                work.push(move)
                out[len(work.move_stack)] = engine.analyse(work, depth=12)
            return out

        def done(result):
            if self.closed:
                return
            self.analyse_btn.config(state="normal", text="Analyse game")
            if isinstance(result, Exception):
                self._set_note(f"The engine could not analyse the game: {result}")
                return
            self.evals = result
            self.rows = analyse_game(self.board, self.evals, self.human_color)
            self.stats = summarise(self.rows, self.human_color)
            self._populate_table()
            self._render_summary()
            self._set_note("Analysis complete. Click any move to see the coach note.")
            self.select(self.selected_ply or len(self.rows))

        self.worker.submit(2, job, done)

    def practise_mistakes(self) -> None:
        bad = [
            row
            for row in self.rows
            if row["is_human"]
            and row["label"] in ("Mistake", "Blunder")
            and row["best"] is not None
        ]
        if not bad:
            self._set_note(
                "No mistakes to practise yet. Analyse the game or play a few more moves."
            )
            return
        if self.on_practise is not None:
            self.on_practise(bad)
            self._set_note(f"Added {len(bad)} position(s) from this game to your puzzles.")
        else:
            from app.puzzles import save_mistakes

            count = save_mistakes(bad)
            self._set_note(f"Added {count} position(s) from this game to your puzzles.")

    def destroy(self) -> None:
        self.closed = True
        super().destroy()
