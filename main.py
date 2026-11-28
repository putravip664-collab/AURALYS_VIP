import json
import os
import shutil
import time
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

APP_NAME = "AURALYS VIP"
BG = (0.035, 0.047, 0.040, 1)
PANEL = (0.075, 0.095, 0.082, 1)
GREEN = (0.20, 0.82, 0.49, 1)
WHITE = (0.94, 0.97, 0.95, 1)
MUTED = (0.62, 0.69, 0.64, 1)


def is_android():
    try:
        from android import activity  # noqa: F401
        return True
    except Exception:
        return False


class AudioEngine:
    """Uses Android's native MediaPlayer on Android; Kivy SoundLoader elsewhere."""

    def __init__(self):
        self.backend = None
        self.player = None
        self.path = None
        self.is_playing = False

    def load_and_play(self, path):
        self.stop()
        self.path = path

        if is_android():
            from jnius import autoclass
            MediaPlayer = autoclass("android.media.MediaPlayer")
            self.player = MediaPlayer()
            self.player.setDataSource(path)
            self.player.prepare()
            self.player.start()
            self.backend = "android"
        else:
            from kivy.core.audio import SoundLoader
            self.player = SoundLoader.load(path)
            if self.player is None:
                raise RuntimeError("Format audio ini tidak didukung oleh backend Kivy pada perangkat ini.")
            self.player.play()
            self.backend = "kivy"

        self.is_playing = True

    def toggle(self):
        if not self.player:
            return
        if self.is_playing:
            self.player.pause()
            self.is_playing = False
        else:
            if self.backend == "android":
                self.player.start()
            else:
                self.player.play()
            self.is_playing = True

    def stop(self):
        if self.player:
            try:
                if self.backend == "android":
                    self.player.stop()
                    self.player.release()
                else:
                    self.player.stop()
            except Exception:
                pass
        self.player = None
        self.backend = None
        self.is_playing = False

    def position(self):
        if not self.player:
            return 0
        try:
            if self.backend == "android":
                return self.player.getCurrentPosition() / 1000.0
            return float(self.player.get_pos())
        except Exception:
            return 0

    def duration(self):
        if not self.player:
            return 0
        try:
            if self.backend == "android":
                return self.player.getDuration() / 1000.0
            return float(self.player.length or 0)
        except Exception:
            return 0


class AuralysApp(App):
    def build(self):
        self.title = APP_NAME
        Window.clearcolor = BG

        self.data_dir = Path(self.user_data_dir)
        self.music_dir = self.data_dir / "music"
        self.music_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "library.json"

        self.tracks = []
        self.playlists = {"Favorites": []}
        self.current_index = -1
        self.current_playlist = None
        self.engine = AudioEngine()
        self._load_database()

        self.root = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(9))
        self._build_header()
        self._build_main_area()
        self._build_player_bar()
        self._build_navigation()

        Clock.schedule_interval(self._update_player, 0.5)
        self.refresh_library()
        return self.root

    def make_label(self, text, size=14, color=WHITE, bold=False, height=None):
        label = Label(
            text=text, font_size=dp(size), color=color, bold=bold,
            halign="left", valign="middle",
            size_hint_y=None, height=dp(height or 34)
        )
        label.bind(size=lambda obj, value: setattr(obj, "text_size", (value[0], None)))
        return label

    def make_button(self, text, callback, primary=False, width=None):
        btn = Button(
            text=text, size_hint=(None, None), size=(dp(width or 100), dp(42)),
            background_normal="", background_color=GREEN if primary else PANEL,
            color=(0.025, 0.05, 0.035, 1) if primary else WHITE,
            bold=primary, font_size=dp(12)
        )
        btn.bind(on_release=callback)
        return btn

    def _build_header(self):
        header = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(8))
        brand = Label(
            text="[b][color=35d17d]AURALYS[/color][/b] [color=ffffff]VIP[/color]",
            markup=True, font_size=dp(23), halign="left"
        )
        brand.bind(size=lambda obj, value: setattr(obj, "text_size", value))
        header.add_widget(brand)
        header.add_widget(self.make_button("+ IMPORT", self.open_import, primary=True, width=100))
        self.root.add_widget(header)

    def _build_main_area(self):
        self.content = BoxLayout(orientation="vertical", spacing=dp(8))
        self.root.add_widget(self.content)

    def _build_player_bar(self):
        self.player_bar = BoxLayout(
            orientation="vertical", padding=dp(9), spacing=dp(5),
            size_hint_y=None, height=dp(91)
        )
        self.player_bar.canvas.before.clear()
        from kivy.graphics import Color, RoundedRectangle
        with self.player_bar.canvas.before:
            Color(*PANEL)
            self._player_bg = RoundedRectangle(pos=self.player_bar.pos, size=self.player_bar.size, radius=[dp(12)])
        self.player_bar.bind(pos=self._update_player_bg, size=self._update_player_bg)

        row = BoxLayout(spacing=dp(7))
        self.now_label = self.make_label("Choose a song to start listening", 12, WHITE, True)
        row.add_widget(self.now_label)
        row.add_widget(self.make_button("|<", self.previous_track, width=42))
        self.play_btn = self.make_button("PLAY", self.toggle_playback, primary=True, width=65)
        row.add_widget(self.play_btn)
        row.add_widget(self.make_button(">|", self.next_track, width=42))
        self.player_bar.add_widget(row)

        self.progress_label = self.make_label("0:00  •  0:00", 10, MUTED, height=20)
        self.player_bar.add_widget(self.progress_label)
        self.root.add_widget(self.player_bar)

    def _update_player_bg(self, *_):
        self._player_bg.pos = self.player_bar.pos
        self._player_bg.size = self.player_bar.size

    def _build_navigation(self):
        nav = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(5))
        for title, callback in [
            ("HOME", self.show_home),
            ("SEARCH", self.show_search),
            ("YOUR LIBRARY", self.show_library),
            ("PLAYLISTS", self.show_playlists),
        ]:
            nav.add_widget(self.make_button(title, callback, width=dp(85)))
        self.root.add_widget(nav)

    def _clear_content(self):
        self.content.clear_widgets()

    def _section_title(self, title, subtitle=None):
        self.content.add_widget(self.make_label(title, 22, WHITE, True, 38))
        if subtitle:
            self.content.add_widget(self.make_label(subtitle, 11, MUTED, height=25))

    def show_home(self, *_):
        self._clear_content()
        self._section_title("Good music, your way.", "Your personal, offline music space.")
        card = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(6),
                         size_hint_y=None, height=dp(112))
        from kivy.graphics import Color, RoundedRectangle
        with card.canvas.before:
            Color(0.08, 0.19, 0.12, 1)
            card.bg = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(13)])
        card.bind(pos=lambda o, v: setattr(o.bg, "pos", v),
                  size=lambda o, v: setattr(o.bg, "size", v))
        card.add_widget(self.make_label("YOUR MUSIC. YOUR WORLD.", 17, GREEN, True))
        card.add_widget(self.make_label(
            f"{len(self.tracks)} songs in your library • No ads inserted by Auralys",
            11, WHITE
        ))
        self.content.add_widget(card)
        self.content.add_widget(self.make_label("Recently added", 16, WHITE, True))
        self._add_track_list(self.tracks[-5:][::-1])
        self.content.add_widget(self.make_label(
            "Tip: Import audio files you own or are licensed to use.",
            10, MUTED, height=28
        ))

    def show_library(self, *_):
        self._clear_content()
        self._section_title("Your Library", f"{len(self.tracks)} imported tracks")
        self._add_track_list(self.tracks)

    def show_search(self, *_):
        self._clear_content()
        self._section_title("Search", "Find songs in your imported library.")
        field = TextInput(
            hint_text="Search title or filename...", multiline=False,
            size_hint_y=None, height=dp(45), background_color=PANEL,
            foreground_color=WHITE, hint_text_color=MUTED,
            cursor_color=GREEN, padding=[dp(10), dp(12)]
        )
        self.content.add_widget(field)
        results = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        results.bind(minimum_height=results.setter("height"))
        scroll = ScrollView()
        scroll.add_widget(results)
        self.content.add_widget(scroll)

        def search(*_):
            results.clear_widgets()
            query = field.text.strip().lower()
            matches = [t for t in self.tracks if query in t["title"].lower()]
            for track in matches:
                results.add_widget(self._track_row(track))
        field.bind(text=search)
        search()

    def show_playlists(self, *_):
        self._clear_content()
        self._section_title("Playlists", "Make collections from your imported music.")
        self.content.add_widget(self.make_button("+ CREATE PLAYLIST", self.create_playlist, True, 150))
        for name, ids in self.playlists.items():
            row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
            row.add_widget(self.make_label(f"{name}  •  {len(ids)} songs", 13))
            row.add_widget(self.make_button("OPEN", lambda _, n=name: self.open_playlist(n), width=65))
            self.content.add_widget(row)

    def _add_track_list(self, tracks):
        scroll = ScrollView()
        items = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        items.bind(minimum_height=items.setter("height"))
        for track in tracks:
            items.add_widget(self._track_row(track))
        scroll.add_widget(items)
        self.content.add_widget(scroll)

    def _track_row(self, track):
        row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(5))
        title = self.make_label(track["title"], 12, WHITE, True)
        row.add_widget(title)
        row.add_widget(self.make_button("PLAY", lambda _, t=track: self.play_track(t), True, 58))
        row.add_widget(self.make_button("•••", lambda _, t=track: self.track_options(t), width=42))
        return row

    def refresh_library(self):
        # Refresh the visible screen after imports or playlist edits.
        pass

    def open_import(self, *_):
        if is_android():
            self._android_pick_file()
        else:
            self._desktop_pick_file()

    def _desktop_pick_file(self):
        from kivy.uix.filechooser import FileChooserListView
        chooser = FileChooserListView(filters=["*.mp3", "*.wav", "*.ogg", "*.m4a", "*.flac", "*.aac"])
        box = BoxLayout(orientation="vertical", spacing=dp(8))
        box.add_widget(chooser)
        buttons = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(8))
        popup = Popup(title="Import music", content=box, size_hint=(0.92, 0.88))
        buttons.add_widget(self.make_button("CANCEL", lambda *_: popup.dismiss()))
        buttons.add_widget(self.make_button("IMPORT", lambda *_: (self._import_path(chooser.selection[0]) if chooser.selection else None, popup.dismiss()), True))
        box.add_widget(buttons)
        popup.open()

    def _android_pick_file(self):
        try:
            from android import activity
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("audio/*")
            activity.bind(on_activity_result=self._on_android_activity_result)
            activity.start_activity_for_result(intent, 7412)
        except Exception as exc:
            self._message("File picker error", str(exc))

    def _on_android_activity_result(self, request_code, result_code, intent):
        if request_code != 7412 or intent is None:
            return
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            uri = intent.getData()
            resolver = activity.getContentResolver()
            stream = resolver.openInputStream(uri)
            mime = resolver.getType(uri) or "audio/mpeg"
            ext = {
                "audio/mpeg": ".mp3", "audio/mp4": ".m4a",
                "audio/aac": ".aac", "audio/ogg": ".ogg",
                "audio/wav": ".wav", "audio/flac": ".flac",
                "audio/x-wav": ".wav"
            }.get(mime, ".audio")
            destination = self.music_dir / f"track_{int(time.time() * 1000)}{ext}"
            with open(destination, "wb") as output:
                while True:
                    byte = stream.read()
                    if byte == -1:
                        break
                    output.write(bytes([byte]))
            stream.close()
            self._register_track(str(destination))
        except Exception as exc:
            self._message("Import failed", str(exc))

    def _import_path(self, path):
        try:
            source = Path(path)
            destination = self.music_dir / source.name
            if source.resolve() != destination.resolve():
                shutil.copy2(source, destination)
            self._register_track(str(destination))
        except Exception as exc:
            self._message("Import failed", str(exc))

    def _register_track(self, path):
        name = Path(path).stem.replace("_", " ").strip() or "Unknown track"
        if any(t["path"] == path for t in self.tracks):
            self._message("Already imported", name)
            return
        track = {"title": name, "path": path}
        self.tracks.append(track)
        self._save_database()
        self.show_library()
        self._message("Added to library", name)

    def play_track(self, track):
        try:
            self.engine.load_and_play(track["path"])
            self.current_index = self.tracks.index(track)
            self.now_label.text = track["title"]
            self.play_btn.text = "PAUSE"
        except Exception as exc:
            self._message("Playback error", str(exc))

    def toggle_playback(self, *_):
        if not self.engine.player:
            if self.tracks:
                self.play_track(self.tracks[0])
            else:
                self._message("Your library is empty", "Import an audio file to begin.")
            return
        try:
            self.engine.toggle()
            self.play_btn.text = "PAUSE" if self.engine.is_playing else "PLAY"
        except Exception as exc:
            self._message("Playback error", str(exc))

    def next_track(self, *_):
        if not self.tracks:
            return
        self.current_index = (self.current_index + 1) % len(self.tracks)
        self.play_track(self.tracks[self.current_index])

    def previous_track(self, *_):
        if not self.tracks:
            return
        self.current_index = (self.current_index - 1) % len(self.tracks)
        self.play_track(self.tracks[self.current_index])

    def _update_player(self, _dt):
        if self.engine.player:
            pos = self.engine.position()
            dur = self.engine.duration()
            self.progress_label.text = f"{self._time(pos)}  •  {self._time(dur)}"
            if dur > 0 and pos >= dur - 0.6 and self.engine.is_playing:
                self.next_track()

    @staticmethod
    def _time(seconds):
        seconds = max(0, int(seconds))
        return f"{seconds // 60}:{seconds % 60:02d}"

    def track_options(self, track):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        popup = Popup(title=track["title"], content=box, size_hint=(0.85, 0.48))
        box.add_widget(self.make_button("ADD TO PLAYLIST", lambda *_: (popup.dismiss(), self.choose_playlist(track))))
        box.add_widget(self.make_button("ADD / REMOVE FAVORITE", lambda *_: (self.toggle_favorite(track), popup.dismiss())))
        box.add_widget(self.make_button("CANCEL", lambda *_: popup.dismiss()))
        popup.open()

    def toggle_favorite(self, track):
        favorites = self.playlists.setdefault("Favorites", [])
        if track["path"] in favorites:
            favorites.remove(track["path"])
            message = "Removed from Favorites"
        else:
            favorites.append(track["path"])
            message = "Added to Favorites"
        self._save_database()
        self._message("Favorites", message)

    def create_playlist(self, *_):
        field = TextInput(hint_text="Playlist name", multiline=False, size_hint_y=None, height=dp(45))
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        popup = Popup(title="Create playlist", content=box, size_hint=(0.85, 0.35))
        box.add_widget(field)
        box.add_widget(self.make_button("CREATE", lambda *_: self._finish_create_playlist(field.text, popup), True))
        popup.open()

    def _finish_create_playlist(self, name, popup):
        name = name.strip()
        if name and name not in self.playlists:
            self.playlists[name] = []
            self._save_database()
            popup.dismiss()
            self.show_playlists()
        elif name in self.playlists:
            self._message("Playlist exists", "Choose another name.")

    def choose_playlist(self, track):
        names = [n for n in self.playlists if n != "Favorites"]
        if not names:
            self._message("No playlists", "Create a playlist first.")
            return
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        popup = Popup(title="Choose playlist", content=box, size_hint=(0.85, 0.7))
        for name in names:
            box.add_widget(self.make_button(name, lambda _, n=name: self._add_to_playlist(track, n, popup)))
        popup.open()

    def _add_to_playlist(self, track, name, popup):
        path = track["path"]
        if path not in self.playlists[name]:
            self.playlists[name].append(path)
        self._save_database()
        popup.dismiss()
        self._message("Playlist updated", f"Added to {name}")

    def open_playlist(self, name):
        self._clear_content()
        paths = set(self.playlists.get(name, []))
        tracks = [t for t in self.tracks if t["path"] in paths]
        self._section_title(name, f"{len(tracks)} songs")
        self._add_track_list(tracks)

    def _load_database(self):
        if self.db_path.exists():
            try:
                data = json.loads(self.db_path.read_text(encoding="utf-8"))
                self.playlists = data.get("playlists", {"Favorites": []})
                for item in data.get("tracks", []):
                    if Path(item.get("path", "")).is_file():
                        self.tracks.append(item)
            except Exception:
                self.tracks = []
                self.playlists = {"Favorites": []}

    def _save_database(self):
        data = {"tracks": self.tracks, "playlists": self.playlists}
        self.db_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _message(self, title, message):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        popup = Popup(title=title, content=box, size_hint=(0.86, 0.38))
        box.add_widget(self.make_label(message, 12, WHITE))
        box.add_widget(self.make_button("OK", lambda *_: popup.dismiss(), True))
        popup.open()

    def on_stop(self):
        self.engine.stop()
        self._save_database()


if __name__ == "__main__":
    AuralysApp().run()
