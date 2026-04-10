"""Rocky Voice GUI - Main application window."""

import threading

import customtkinter as ctk

import tts_engine
import virtual_mic
from config import load_config
from llm_transform import llm_transform
from .settings_panel import SettingsPanel

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class RockyVoiceApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Rocky Voice")
        self.geometry("640x600")
        self.minsize(520, 540)

        self._cfg = load_config()
        self._busy = False
        self._audio_cache: dict | None = None
        self._updating_rocky_text = False

        self._build_ui()
        self._bind_shortcuts()
        self._warm_tts_async()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 0))

        ctk.CTkLabel(
            header,
            text="Rocky Voice",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Settings",
            width=110,
            fg_color="gray25",
            hover_color="gray35",
            command=self._open_settings,
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="INPUT TEXT",
            anchor="w",
            font=ctk.CTkFont(size=11),
            text_color="gray60",
        ).pack(fill="x", padx=22, pady=(20, 4))

        self._input_box = ctk.CTkTextbox(
            self,
            height=120,
            wrap="word",
            font=ctk.CTkFont(size=14),
        )
        self._input_box.pack(fill="x", padx=20)

        self._transform_btn = ctk.CTkButton(
            self,
            text="Transform to Rocky-speak",
            height=38,
            font=ctk.CTkFont(size=14),
            command=self._on_transform,
        )
        self._transform_btn.pack(fill="x", padx=20, pady=(10, 0))

        rocky_header = ctk.CTkFrame(self, fg_color="transparent")
        rocky_header.pack(fill="x", padx=22, pady=(16, 4))
        ctk.CTkLabel(
            rocky_header,
            text="ROCKY TEXT",
            anchor="w",
            font=ctk.CTkFont(size=11),
            text_color="gray60",
        ).pack(side="left")
        self._source_label = ctk.CTkLabel(
            rocky_header,
            text="",
            anchor="e",
            font=ctk.CTkFont(size=11),
            text_color="gray50",
        )
        self._source_label.pack(side="right")

        self._rocky_box = ctk.CTkTextbox(
            self,
            height=110,
            wrap="word",
            font=ctk.CTkFont(size=14),
            text_color="#7EC8E3",
        )
        self._rocky_box.pack(fill="x", padx=20)
        self._rocky_box.bind("<KeyRelease>", self._on_rocky_text_edited)
        self._rocky_box.bind("<<Paste>>", self._on_rocky_text_edited)
        self._rocky_box.bind("<<Cut>>", self._on_rocky_text_edited)

        action_row = ctk.CTkFrame(self, fg_color="transparent")
        action_row.pack(fill="x", padx=20, pady=(10, 0))

        self._preview_btn = ctk.CTkButton(
            action_row,
            text="Preview Sound",
            height=38,
            font=ctk.CTkFont(size=14),
            fg_color="gray30",
            hover_color="gray40",
            command=self._on_preview,
        )
        self._preview_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self._speak_btn = ctk.CTkButton(
            action_row,
            text="Speak via Rocky Voice",
            height=38,
            font=ctk.CTkFont(size=14),
            fg_color="#1f6aa5",
            hover_color="#144e7a",
            command=self._on_speak,
        )
        self._speak_btn.pack(side="left", fill="x", expand=True, padx=(6, 0))

        status_frame = ctk.CTkFrame(self, height=48, fg_color="gray15", corner_radius=8)
        status_frame.pack(fill="x", padx=20, pady=16)
        status_frame.pack_propagate(False)

        self._status_label = ctk.CTkLabel(
            status_frame,
            text="Ready  |  Ctrl+Enter = Transform  |  Ctrl+Shift+Enter = Speak",
            font=ctk.CTkFont(size=12),
            text_color="gray55",
            anchor="w",
        )
        self._status_label.pack(side="left", padx=14)

        self._progress = ctk.CTkProgressBar(status_frame, width=90)
        self._progress.set(0)
        self._progress.pack(side="right", padx=14)

        self._device_badge = ctk.CTkLabel(
            self,
            text=self._device_text(),
            font=ctk.CTkFont(size=11),
            text_color="gray45",
        )
        self._device_badge.pack(pady=(0, 10))

    def _bind_shortcuts(self):
        self.bind("<Control-Return>", lambda event: self._on_transform())
        self.bind("<Control-Shift-Return>", lambda event: self._on_speak())

    def _device_text(self) -> str:
        configured_index = self._cfg.get("device_index")
        if configured_index is None:
            auto_index = virtual_mic.find_virtual_mic()
            output_name = (
                f"Auto ({virtual_mic.get_device_name(auto_index)})"
                if auto_index is not None
                else "Auto (System Default)"
            )
        else:
            output_name = virtual_mic.get_device_name(configured_index)

        model = self._cfg.get("model", "yourtts")
        speed = self._cfg.get("speed", 1.5)
        return f"Model: {model}  |  Speed: {speed}x  |  Output: {output_name}"

    def _set_status(self, message: str, color: str = "gray55"):
        self._status_label.configure(text=message, text_color=color)
        self.update_idletasks()

    def _set_rocky_text(self, text: str):
        self._updating_rocky_text = True
        self._rocky_box.delete("1.0", "end")
        self._rocky_box.insert("end", text)
        self._updating_rocky_text = False

    def _get_rocky_text(self) -> str:
        return self._rocky_box.get("1.0", "end").strip()

    def _on_rocky_text_edited(self, _event=None):
        if self._updating_rocky_text:
            return
        self._audio_cache = None
        if self._get_rocky_text():
            self._source_label.configure(text="Edited", text_color="#d4a24c")
        else:
            self._source_label.configure(text="", text_color="gray50")

    def _set_busy(self, busy: bool):
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._transform_btn.configure(state=state)
        self._preview_btn.configure(state=state)
        self._speak_btn.configure(state=state)
        if busy:
            self._progress.configure(mode="indeterminate")
            self._progress.start()
        else:
            self._progress.stop()
            self._progress.configure(mode="determinate")
            self._progress.set(0)

    def _open_settings(self):
        def on_save(cfg):
            self._cfg = cfg
            self._audio_cache = None
            self._device_badge.configure(text=self._device_text())
            self._warm_tts_async()

        SettingsPanel(self, on_save=on_save)

    def _warm_tts_async(self):
        if self._cfg.get("model") != "yourtts":
            return

        def worker():
            try:
                tts_engine.preload_model("yourtts")
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _get_cached_audio(self, rocky_text: str) -> bytes | None:
        model = self._cfg.get("model", "yourtts")
        speed = self._cfg.get("speed", 1.5)
        cache_key = (rocky_text, model, speed)
        if self._audio_cache and self._audio_cache.get("key") == cache_key:
            return self._audio_cache.get("wav")
        return None

    def _generate_audio(self, rocky_text: str) -> bytes | None:
        cached_audio = self._get_cached_audio(rocky_text)
        if cached_audio:
            return cached_audio

        model = self._cfg.get("model", "yourtts")
        speed = self._cfg.get("speed", 1.5)
        wav = tts_engine.generate_audio(rocky_text, model=model, speed=speed)
        if wav:
            self._audio_cache = {
                "key": (rocky_text, model, speed),
                "wav": wav,
            }
        return wav

    def _on_transform(self):
        if self._busy:
            return

        text = self._input_box.get("1.0", "end").strip()
        if not text:
            self._set_status("Enter some text first.", "orange")
            return

        self._set_busy(True)
        self._set_status("Transforming to Rocky-speak...", "gray55")

        def worker():
            try:
                api_key = self._cfg.get("api_key", "")
                rocky_text, source = llm_transform(text, api_key)

                def update_ui():
                    self._set_rocky_text(rocky_text)
                    self._audio_cache = None
                    if source == "llm":
                        self._source_label.configure(text="OpenRouter Free LLM", text_color="#5b9bd5")
                        self._set_status("Transformed via OpenRouter free LLM.", "#5b9bd5")
                    else:
                        reason = (
                            "OpenRouter unavailable or rate-limited - using rule-based"
                            if api_key
                            else "no API key - using rule-based"
                        )
                        self._source_label.configure(text="Rule-based", text_color="gray50")
                        self._set_status(f"Transformed ({reason}).", "orange")

                self.after(0, update_ui)
            except Exception as exc:
                self.after(0, lambda: self._set_status(f"Error: {exc}", "red"))
            finally:
                self.after(0, lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()

    def _on_preview(self):
        if self._busy:
            return

        rocky_text = self._get_rocky_text()
        if not rocky_text:
            self._set_status("Transform text first.", "orange")
            return

        self._set_busy(True)
        self._set_status("Preparing preview audio...", "gray55")

        def worker():
            try:
                wav = self._generate_audio(rocky_text)
                if not wav:
                    self.after(
                        0,
                        lambda: self._set_status(
                            "Error: TTS generation failed. Check Rocky TTS setup.",
                            "red",
                        ),
                    )
                    return

                self.after(0, lambda: self._set_status("Playing preview...", "#5b9bd5"))
                virtual_mic.play_preview(wav)
                self.after(0, lambda: self._set_status("Preview finished.", "#4caf50"))
            except FileNotFoundError as exc:
                self.after(0, lambda: self._set_status(f"Missing file: {exc}", "red"))
            except RuntimeError as exc:
                self.after(0, lambda: self._set_status(f"Error: {exc}", "red"))
            except Exception as exc:
                self.after(0, lambda: self._set_status(f"Error: {exc}", "red"))
            finally:
                self.after(0, lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()

    def _on_speak(self):
        if self._busy:
            return

        rocky_text = self._get_rocky_text()
        if not rocky_text:
            self._set_status("Transform text first.", "orange")
            return

        self._set_busy(True)
        self._set_status("Generating Rocky voice audio...", "gray55")

        def worker():
            try:
                wav = self._generate_audio(rocky_text)
                if not wav:
                    self.after(
                        0,
                        lambda: self._set_status(
                            "Error: TTS generation failed. Check Rocky TTS setup.",
                            "red",
                        ),
                    )
                    return

                self.after(0, lambda: self._set_status("Speaking...", "#5b9bd5"))

                configured_index = self._cfg.get("device_index")
                used_device_index = virtual_mic.play_to_device(
                    wav,
                    device_index=configured_index,
                    prefer_virtual_mic=True,
                )

                if configured_index is None and used_device_index is None:
                    done_text = "Done. No virtual mic found, used system default output."
                elif configured_index is None:
                    device_name = virtual_mic.get_device_name(used_device_index)
                    done_text = f"Done. Auto-routed to {device_name}."
                else:
                    done_text = "Done."

                self.after(0, lambda: self._set_status(done_text, "#4caf50"))
            except FileNotFoundError as exc:
                self.after(0, lambda: self._set_status(f"Missing file: {exc}", "red"))
            except RuntimeError as exc:
                self.after(0, lambda: self._set_status(f"Error: {exc}", "red"))
            except Exception as exc:
                self.after(0, lambda: self._set_status(f"Error: {exc}", "red"))
            finally:
                self.after(0, lambda: self._set_busy(False))

        threading.Thread(target=worker, daemon=True).start()
