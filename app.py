from __future__ import annotations

import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from flac_to_mp3_core import ConversionError, ConversionOptions, convert_path

APP_NAME = "Eest Audio Converter"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("860x620")
        self.minsize(760, 520)

        self.worker_thread: threading.Thread | None = None
        self.events: queue.Queue = queue.Queue()

        self.input_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.bitrate = tk.StringVar(value="320k")
        self.default_genre = tk.StringVar(value="Other")
        self.default_year = tk.StringVar(value="")
        self.recursive = tk.BooleanVar(value=True)
        self.overwrite = tk.BooleanVar(value=False)
        self.status_text = tk.StringVar(value="Вибери FLAC-файл або папку для старту.")

        self._build_ui()
        self.after(150, self._poll_events)

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)

        title = ttk.Label(root, text=APP_NAME, font=("Segoe UI", 20, "bold"))
        title.pack(anchor="w")
        subtitle = ttk.Label(
            root,
            text="Конвертація FLAC → MP3 зі збереженням тегів, обкладинки та пакетною обробкою.",
        )
        subtitle.pack(anchor="w", pady=(4, 14))

        paths = ttk.LabelFrame(root, text="Шляхи", padding=12)
        paths.pack(fill="x")
        self._path_row(paths, "Вхідний файл або папка", self.input_path, self._choose_input)
        self._path_row(paths, "Папка збереження", self.output_path, self._choose_output)

        options = ttk.LabelFrame(root, text="Параметри", padding=12)
        options.pack(fill="x", pady=(12, 0))
        options.columnconfigure(1, weight=1)
        options.columnconfigure(3, weight=1)

        ttk.Label(options, text="Бітрейт").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=6)
        bitrate_combo = ttk.Combobox(options, textvariable=self.bitrate, values=["128k", "192k", "256k", "320k"], state="readonly", width=12)
        bitrate_combo.grid(row=0, column=1, sticky="w", pady=6)

        ttk.Label(options, text="Жанр за замовчуванням").grid(row=0, column=2, sticky="w", padx=(18, 8), pady=6)
        ttk.Entry(options, textvariable=self.default_genre).grid(row=0, column=3, sticky="ew", pady=6)

        ttk.Label(options, text="Рік за замовчуванням").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=6)
        ttk.Entry(options, textvariable=self.default_year, width=14).grid(row=1, column=1, sticky="w", pady=6)

        ttk.Checkbutton(options, text="Шукати FLAC рекурсивно", variable=self.recursive).grid(row=1, column=2, sticky="w", padx=(18, 8), pady=6)
        ttk.Checkbutton(options, text="Перезаписувати MP3, якщо вже існує", variable=self.overwrite).grid(row=1, column=3, sticky="w", pady=6)

        actions = ttk.Frame(root)
        actions.pack(fill="x", pady=(12, 0))
        self.start_button = ttk.Button(actions, text="Почати конвертацію", command=self.start_conversion)
        self.start_button.pack(side="left")
        ttk.Button(actions, text="Очистити лог", command=self.clear_log).pack(side="left", padx=(8, 0))

        progress_frame = ttk.Frame(root)
        progress_frame.pack(fill="x", pady=(12, 0))
        self.progress = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress.pack(fill="x")
        ttk.Label(progress_frame, textvariable=self.status_text).pack(anchor="w", pady=(6, 0))

        log_frame = ttk.LabelFrame(root, text="Лог", padding=8)
        log_frame.pack(fill="both", expand=True, pady=(12, 0))
        self.log = tk.Text(log_frame, wrap="word", font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)
        self.log.insert("end", "Готово до роботи.\n")
        self.log.configure(state="disabled")

    def _path_row(self, parent: ttk.Widget, label: str, variable: tk.StringVar, command) -> None:
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=24).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="Огляд...", command=command).pack(side="left")

    def _choose_input(self) -> None:
        choice = messagebox.askyesnocancel(APP_NAME, "Так = вибрати папку\nНі = вибрати один FLAC-файл")
        if choice is None:
            return
        if choice:
            path = filedialog.askdirectory(title="Вибери папку з FLAC")
        else:
            path = filedialog.askopenfilename(title="Вибери FLAC-файл", filetypes=[("FLAC", "*.flac")])
        if path:
            self.input_path.set(path)
            if not self.output_path.get().strip():
                default_output = Path(path).parent / "Converted"
                self.output_path.set(str(default_output))

    def _choose_output(self) -> None:
        path = filedialog.askdirectory(title="Вибери папку збереження")
        if path:
            self.output_path.set(path)

    def clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_conversion(self) -> None:
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showinfo(APP_NAME, "Конвертація вже виконується.")
            return

        input_value = self.input_path.get().strip()
        output_value = self.output_path.get().strip()
        if not input_value:
            messagebox.showwarning(APP_NAME, "Спочатку вибери FLAC-файл або папку.")
            return

        options = ConversionOptions(
            input_path=Path(input_value),
            output_dir=Path(output_value) if output_value else None,
            recursive=self.recursive.get(),
            bitrate=self.bitrate.get(),
            overwrite=self.overwrite.get(),
            default_genre=(self.default_genre.get().strip() or "Other"),
            default_year=self.default_year.get().strip(),
        )

        self.progress["value"] = 0
        self.progress["maximum"] = 100
        self.status_text.set("Запуск конвертації...")
        self.start_button.configure(state="disabled")
        self.append_log(f"Старт: {options.input_path}")
        self.worker_thread = threading.Thread(target=self._run_conversion, args=(options,), daemon=True)
        self.worker_thread.start()

    def _run_conversion(self, options: ConversionOptions) -> None:
        def on_progress(current: int, total: int, result) -> None:
            self.events.put(("progress", current, total, result))

        try:
            results = convert_path(options, progress_callback=on_progress)
            self.events.put(("done", results))
        except ConversionError as exc:
            self.events.put(("fatal", str(exc)))
        except Exception as exc:  # noqa: BLE001
            self.events.put(("fatal", str(exc)))

    def _poll_events(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        self.after(150, self._poll_events)

    def _handle_event(self, event) -> None:
        kind = event[0]
        if kind == "progress":
            _, current, total, result = event
            percent = round(current / total * 100)
            self.progress["maximum"] = 100
            self.progress["value"] = percent
            self.status_text.set(f"{current}/{total}: {result.source.name} → {result.status}")
            prefix = "✅" if result.status == "ok" else ("⏭️" if result.status == "skipped" else "❌")
            destination = f" -> {result.destination}" if result.destination else ""
            self.append_log(f"{prefix} {result.source}{destination} | {result.message}")
        elif kind == "done":
            _, results = event
            success = sum(1 for item in results if item.status == "ok")
            skipped = sum(1 for item in results if item.status == "skipped")
            failed = sum(1 for item in results if item.status == "error")
            self.status_text.set(f"Готово: успішно {success}, пропущено {skipped}, помилок {failed}")
            self.start_button.configure(state="normal")
            if failed:
                messagebox.showwarning(APP_NAME, f"Конвертацію завершено з помилками. Успішно: {success}, помилок: {failed}")
            else:
                messagebox.showinfo(APP_NAME, f"Конвертацію завершено. Успішно: {success}, пропущено: {skipped}")
        elif kind == "fatal":
            _, message = event
            self.status_text.set("Помилка запуску")
            self.start_button.configure(state="normal")
            messagebox.showerror(APP_NAME, message)
            self.append_log(f"❌ {message}")


if __name__ == "__main__":
    app = App()
    app.mainloop()
