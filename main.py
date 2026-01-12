import sqlite3
import os
import random
import time
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen
from kivymd.app import MDApp
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.core.audio import SoundLoader
from kivy.properties import StringProperty, ObjectProperty, NumericProperty, BooleanProperty
from kivymd.uix.list import OneLineAvatarIconListItem
from kivymd.uix.button import MDIconButton, MDRaisedButton
from kivymd.toast import toast
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import AsyncImage
from kivymd.uix.fitimage import FitImage
from kivymd.uix.textfield import MDTextField
from kivy.clock import Clock
import shutil
from kivy.utils import platform

# --- FIX 1: Only set window size if not on Android ---
if platform != 'android':
    Window.size = (420, 860)

def init_db(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS songs 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                       title TEXT, artist TEXT, path TEXT, cover_path TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS playlists 
                      (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                       name TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS playlist_songs (
                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                      playlist_id INTEGER,
                      song_id INTEGER,
                      UNIQUE(playlist_id, song_id)
                      )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (
                      id INTEGER PRIMARY KEY AUTOINCREMENT,
                      username TEXT UNIQUE,
                      password TEXT
                      )''')
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        import hashlib
        pwd = hashlib.sha256('password'.encode()).hexdigest()
        cursor.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", ('user', pwd))
    cursor.execute("PRAGMA table_info(songs)")
    cols = [row[1] for row in cursor.fetchall()]
    if 'cover_path' not in cols:
        cursor.execute("ALTER TABLE songs ADD COLUMN cover_path TEXT")
        default_cover = "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?w=500"
        cursor.execute("UPDATE songs SET cover_path = ? WHERE cover_path IS NULL", (default_cover,))
    conn.commit()
    conn.close()

KV = '''
ScreenManager:
    LoginScreen:
    ProfileScreen:
    PlayerScreen:

<LoginScreen>:
    name: 'login'
    canvas.before:
        Color:
            rgba: 0.12, 0.10, 0.10, 1
        Rectangle:
            pos: self.pos
            size: self.size

    FloatLayout:
        MDCard:
            size_hint: 0.94, 0.62
            elevation: 8
            pos_hint: {"center_x": .5, "center_y": .55}
            padding: 22
            radius: [16, ]
            BoxLayout:
                orientation: 'vertical'
                spacing: 12

                FitImage:
                    source: 'profile.png'
                    size_hint: None, None
                    size: dp(96), dp(96)
                    pos_hint: {"center_x": .5}

                MDLabel:
                    text: "Welcome Back"
                    halign: "center"
                    font_style: "H5"
                    bold: True

                MDLabel:
                    text: "Sign in to continue"
                    halign: "center"
                    theme_text_color: "Secondary"
                    size_hint_y: None
                    height: 20

                MDTextField:
                    id: username
                    hint_text: "Username"
                    mode: "fill"
                    size_hint_y: None
                    height: dp(48)
                    pos_hint: {"center_x": .5}

                MDTextField:
                    id: password
                    hint_text: "Password"
                    password: True
                    mode: "fill"
                    size_hint_y: None
                    height: dp(48)
                    pos_hint: {"center_x": .5}

                MDLabel:
                    id: msg
                    text: ""
                    halign: "center"
                    theme_text_color: "Error"
                    size_hint_y: None
                    height: 20

                BoxLayout:
                    size_hint_y: None
                    height: dp(56)
                    spacing: 12

                    MDRaisedButton:
                        text: "Login"
                        md_bg_color: app.theme_cls.primary_color
                        size_hint_x: .48
                        on_release: app.attempt_login(username.text, password.text)

                    MDRaisedButton:
                        text: "Register"
                        md_bg_color: app.theme_cls.primary_color
                        size_hint_x: .48
                        on_release: app.register_user(username.text, password.text)

<ListItemWithDelete>:
    theme_text_color: "Custom"
    text_color: 1, 1, 1, 1
    IconRightWidget:
        icon: "trash-can-outline"
        theme_text_color: "Custom"
        text_color: 1, 0.4, 0.4, 1
        on_release: app.delete_song(root.song_id)

<ProfileScreen>:
    name: 'profile'
    canvas.before:
        Color:
            rgba: 0.65, 0.45, 0.43, 1
        Rectangle:
            pos: self.pos
            size: self.size
   
    BoxLayout:
        orientation: 'vertical'
        padding: [20, 40, 20, 20]
        spacing: 10

        MDLabel:
            text: "Profile"
            halign: "center"
            font_style: "H5"
            bold: True
            size_hint_y: None
            height: 40

        AsyncImage:
            source: 'profile.png'
            size_hint: None, None
            size: dp(100), dp(100)
            pos_hint: {'center_x': .5}
        
        MDLabel:
            text: app.profile_display_name
            halign: "center"
            bold: True
            font_size: app.profile_name_font_size
            size_hint_y: None
            height: self.texture_size[1]

        Widget:
            size_hint_y: None
            height: 40

        MDRaisedButton:
            text: "Log Out"
            md_bg_color: app.theme_cls.primary_color
            size_hint_x: 0.9
            pos_hint: {'center_x': .5}
            size_hint_y: None
            height: dp(44)
            on_release: app.logout()

        ListItemCustom:
            text: "Create Playlist"
            icon: "plus-circle"
            on_touch_down: if self.collide_point(*args[1].pos): app.show_playlist_dialog()

        ListItemCustom:
            text: "Upload Song Cover"
            icon: "plus-circle"
            on_touch_down: if self.collide_point(*args[1].pos): app.open_cover_manager()

        ListItemCustom:
            text: "Upload song"
            icon: "upload"
            on_touch_down: if self.collide_point(*args[1].pos): app.open_file_manager()

        Widget: 

        BoxLayout:
            size_hint_y: None
            height: 80
            MDIconButton:
                icon: "chevron-left-circle"
                user_font_size: "48sp"
            Widget:
            MDIconButton:
                icon: "chevron-right-circle"
                user_font_size: "48sp"
                on_release: root.manager.current = 'player'

<PlayerScreen>:
    name: 'player'
    on_enter: app.load_playlist_from_db()
    
    BoxLayout:
        orientation: 'vertical'
        canvas.before:
            Color:
                rgba: 0.95, 0.95, 0.95, 1
            Rectangle:
                pos: self.pos
                size: self.size

        BoxLayout:
            size_hint_y: None
            height: dp(56)
            padding: [10, 6]
            canvas.before:
                Color:
                    rgba: 0.15, 0.12, 0.12, 1
                Rectangle:
                    pos: self.pos
                    size: self.size
            MDIconButton:
                icon: "arrow-left"
                user_font_size: "28sp"
                theme_text_color: "Custom"
                text_color: 1, 1, 1, 1
                on_release: root.manager.current = 'profile'
            MDLabel:
                text: "Music Player"
                halign: "center"
                theme_text_color: "Custom"
                text_color: 1, 1, 1, 1
                font_style: "H6"
                bold: True
            MDIconButton:
                icon: "playlist-music"
                user_font_size: "28sp"
                theme_text_color: "Custom"
                text_color: 1, 1, 1, 1
                on_release: app.show_playlists_popup()

        BoxLayout:
            orientation: 'vertical'
            padding: [20, 100, 20, 12]
            spacing: 12

            Widget:
                size_hint_y: None
                height: dp(40)

            AnchorLayout:
                size_hint_y: None
                height: dp(180)
                anchor_x: 'center'
                anchor_y: 'center'
                FitImage:
                    source: app.current_cover_image
                    size_hint: None, None
                    size: dp(200), dp(200)
                    pos_hint: {"center_x": .5, "center_y": .5}
                    radius: [16, ]
                    allow_stretch: True
                    keep_ratio: True

            MDLabel:
                text: app.current_song_title
                halign: "center"
                font_style: "H6"
                bold: True
                size_hint_y: None
                height: self.texture_size[1]

            MDLabel:
                text: app.current_artist
                halign: "center"
                theme_text_color: "Secondary"
                size_hint_y: None
                height: self.texture_size[1]

            BoxLayout:
                orientation: 'vertical'
                size_hint_y: None
                height: dp(56)
                padding: [20, 0]
                MDSlider:
                    id: progress_slider
                    min: 0
                    max: app.song_length if app.song_length > 0 else 100
                    step: 0.1
                    value: app.song_pos
                    on_touch_down: if self.collide_point(*args[1].pos): app.start_slider_drag()
                    on_value: app.on_slider_value(self.value)
                    on_touch_up: if self.collide_point(*args[1].pos): app.stop_slider_drag(self.value)
                
                BoxLayout:
                    size_hint_y: None
                    height: dp(22)
                    MDLabel:
                        text: app.current_time
                        font_style: "Caption"
                        halign: "left"
                    MDLabel:
                        text: app.total_time
                        font_style: "Caption"
                        halign: "right"

            AnchorLayout:
                anchor_x: 'center'
                size_hint_y: None
                height: 110
                BoxLayout:
                    size_hint_x: None
                    width: dp(320)
                    pos_hint: {"center_x": .5}
                    spacing: 12
                    MDIconButton:
                        id: shuffle_btn
                        icon: "shuffle"
                        user_font_size: "26sp"
                        theme_text_color: "Custom"
                        text_color: 0, 0, 0, 1
                        md_bg_color: (0.9, 0.9, 0.9, 1) if app.shuffle_enabled else (0, 0, 0, 0)
                        radius: [20, ]
                        on_release: app.toggle_shuffle()
                    MDIconButton:
                        icon: "skip-previous"
                        user_font_size: "34sp"
                        on_release: app.prev_track()
                    MDIconButton:
                        icon: "play-circle" if app.playback_state == "stop" else "pause-circle"
                        user_font_size: "80sp"
                        on_release: app.toggle_playback()
                    MDIconButton:
                        icon: "skip-next"
                        user_font_size: "34sp"
                        on_release: app.next_track()
                    MDIconButton:
                        id: repeat_btn
                        icon: "repeat-once" if app.repeat_mode == 'one' else "repeat"
                        user_font_size: "26sp"
                        theme_text_color: "Custom"
                        text_color: 0, 0, 0, 1
                        md_bg_color: (0.9, 0.9, 0.9, 1) if app.repeat_mode != 'off' else (0, 0, 0, 0)
                        radius: [20, ]
                        on_release: app.toggle_repeat()

        BoxLayout:
            orientation: 'vertical'
            size_hint_y: 0.8
            canvas.before:
                Color:
                    rgba: 0.45, 0.3, 0.3, 1
                RoundedRectangle:
                    pos: self.pos
                    size: self.size
                    radius: [25, 25, 0, 0]
            
            MDLabel:
                text: app.current_playlist_name
                bold: True
                padding: [20, 10]
                theme_text_color: "Custom"
                text_color: 1, 1, 1, 1
                size_hint_y: None
                height: 50

            ScrollView:
                MDList:
                    id: playlist_list

<ListItemCustom>:
    orientation: 'horizontal'
    size_hint_y: None
    height: 64
    padding: [10, 0]
    canvas.before:
        Color:
            rgba: 0, 0, 0, 1
        Line:
            points: [self.x, self.y, self.x + self.width, self.y]
            width: 1.2
    MDLabel:
        text: root.text
        font_style: "Subtitle1"
        bold: True
    MDIconButton:
        icon: root.icon
        pos_hint: {"center_y": .5}
        user_font_size: "28sp"
'''

class ListItemWithDelete(OneLineAvatarIconListItem):
    song_id = NumericProperty(0)

class ProfileScreen(Screen):
    pass

class PlayerScreen(Screen):
    pass

class LoginScreen(Screen):
    pass

class ListItemCustom(BoxLayout):
    text = StringProperty("")
    icon = StringProperty("plus-circle")

class MusicApp(MDApp):
    current_song_title = StringProperty("No Song Selected")
    current_artist = StringProperty("Upload a song to begin")
    current_cover_image = StringProperty("https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?w=500")
    playback_state = StringProperty("stop")
    current_song_id = NumericProperty(0)
    slider_dragging = BooleanProperty(False)
    last_seek_time = NumericProperty(0.0)
    shuffle_enabled = False
    repeat_mode = StringProperty("off")
    song_list = []
    current_index = NumericProperty(-1)
    active_playlist_id = NumericProperty(-1)
    current_playlist_name = StringProperty("My Playlist")
    current_user = StringProperty("")
    profile_display_name = StringProperty("Not logged in")
    profile_name_font_size = NumericProperty(dp(20))
    _play_start_time = None
    _play_offset = 0.0
    
    song_length = NumericProperty(100)
    song_pos = NumericProperty(0)
    current_time = StringProperty("00:00")
    total_time = StringProperty("00:00")
    
    sound = ObjectProperty(None, allownone=True)

    def build(self):
        self.theme_cls.primary_palette = "Brown"
        os.makedirs(self.user_data_dir, exist_ok=True)
        self.db_path = os.path.join(self.user_data_dir, 'music_app.db')
        init_db(self.db_path)

        # REQUEST PERMISSIONS FOR ANDROID
        if platform == 'android':
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.READ_EXTERNAL_STORAGE, Permission.WRITE_EXTERNAL_STORAGE])

        Clock.schedule_interval(self.update_progress, 0.1)
        return Builder.load_string(KV)

    def delete_song(self, song_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT path, cover_path FROM songs WHERE id = ?", (song_id,))
            row = cursor.fetchone()
            song_path = row[0] if row else None
            cover_path = row[1] if row else None
            path_refs = 0
            cover_refs = 0
            if song_path:
                cursor.execute("SELECT COUNT(*) FROM songs WHERE path = ?", (song_path,))
                path_refs = cursor.fetchone()[0]
            if cover_path:
                cursor.execute("SELECT COUNT(*) FROM songs WHERE cover_path = ?", (cover_path,))
                cover_refs = cursor.fetchone()[0]
            cursor.execute('DELETE FROM playlist_songs WHERE song_id = ?', (song_id,))
            cursor.execute("DELETE FROM songs WHERE id = ?", (song_id,))
            conn.commit()
            conn.close()
            def _safe_remove(p, refs):
                if not p:
                    return
                if isinstance(p, str) and (p.startswith('http://') or p.startswith('https://')):
                    return
                p_abs = os.path.abspath(p)
                user_abs = os.path.abspath(self.user_data_dir)
                try:
                    if os.path.commonpath([user_abs, p_abs]) == user_abs and refs <= 1 and os.path.exists(p_abs):
                        os.remove(p_abs)
                except Exception:
                    pass
            _safe_remove(song_path, path_refs)
            _safe_remove(cover_path, cover_refs)
            try:
                self.load_playlist_from_db(self.active_playlist_id)
            except Exception:
                self.load_playlist_from_db()
        except Exception:
            pass

    def update_progress(self, dt):
        if self.playback_state == "play":
            pos = self.get_tracked_pos()
            if self.sound:
                try:
                    audio_pos = self.sound.get_pos()
                    if audio_pos is not None and audio_pos > 0 and abs(audio_pos - pos) > 2.0:
                        pos = audio_pos
                        self._play_offset = audio_pos
                        self._play_start_time = time.time()
                except Exception:
                    pass
            if not getattr(self, 'slider_dragging', False):
                if self.song_length and self.song_length > 0:
                    self.song_pos = min(pos, self.song_length)
                else:
                    self.song_pos = pos
            try:
                self.current_time = self.format_time(self.song_pos)
            except Exception:
                pass
            if self.song_length > 0 and self.song_pos >= max(0, self.song_length - 0.5):
                if self.repeat_mode == 'one':
                    try:
                        self.sound.seek(0)
                        self.sound.play()
                    except Exception:
                        pass
                    self._play_offset = 0.0
                    self._play_start_time = time.time()
                    self.song_pos = 0
                else:
                    self.next_track()

    def format_time(self, seconds):
        minutes = int(seconds // 60)
        seconds = int(seconds % 60)
        return f"{minutes:02d}:{seconds:02d}"

    def seek_song(self, value):
        try:
            self._play_offset = float(value)
        except Exception:
            self._play_offset = value
        if self.playback_state == 'play':
            self._play_start_time = time.time()
        if self.sound:
            try:
                self.sound.seek(value)
            except Exception:
                pass

    def wait_for_length(self, attempts=10, delay=0.1):
        if not getattr(self, 'sound', None):
            return
        length = getattr(self.sound, 'length', None)
        if length and length > 0:
            self.song_length = length
            self.total_time = self.format_time(self.song_length)
            return
        if attempts > 0:
            Clock.schedule_once(lambda dt: self.wait_for_length(attempts-1, delay), delay)

    def get_tracked_pos(self):
        try:
            if self._play_start_time is not None:
                return (self._play_offset or 0.0) + (time.time() - self._play_start_time)
            return float(self._play_offset or 0.0)
        except Exception:
            return float(getattr(self, 'song_pos', 0))

    def start_slider_drag(self):
        self.slider_dragging = True

    def on_slider_value(self, value):
        if getattr(self, 'slider_dragging', False):
            try:
                self.current_time = self.format_time(value)
            except Exception:
                pass
            self.song_pos = value
            try:
                now = time.time()
                if now - (getattr(self, 'last_seek_time', 0) or 0) > 0.12:
                    self.seek_song(value)
                    self.last_seek_time = now
            except Exception:
                pass
        else:
            try:
                self.song_pos = value
            except Exception:
                pass

    def stop_slider_drag(self, value):
        self.slider_dragging = False
        self.seek_song(value)
        self.song_pos = value
        try:
            self.current_time = self.format_time(value)
        except Exception:
            pass

    def load_playlist_from_db(self, playlist_id=None):
        container = self.root.get_screen('player').ids.playlist_list
        container.clear_widgets()
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        if playlist_id is None or playlist_id == -1:
            cursor.execute("SELECT id, title, artist, path, cover_path FROM songs")
        else:
            cursor.execute('''SELECT s.id, s.title, s.artist, s.path, s.cover_path
                              FROM songs s JOIN playlist_songs ps ON s.id = ps.song_id
                              WHERE ps.playlist_id = ?''', (playlist_id,))
        rows = cursor.fetchall()
        if playlist_id is None or playlist_id == -1:
            self.current_playlist_name = "All Songs"
        else:
            cursor.execute("SELECT name FROM playlists WHERE id = ?", (playlist_id,))
            r = cursor.fetchone()
            self.current_playlist_name = r[0] if r else "Playlist"
        self.song_list = [(s_id, title, artist, path, cover) for s_id, title, artist, path, cover in rows]
        for s_id, title, artist, path, cover in self.song_list:
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=dp(56), padding=[10,0])
            btn = Button(text=title, background_color=(0,0,0,0), color=(1,1,1,1), font_size='16sp', size_hint_x=0.75)
            btn.bind(on_release=lambda inst, sid=s_id, t=title, a=artist, p=path, c=cover: self.play_audio(sid, t, a, p, c))
            add_btn = MDIconButton(icon='playlist-plus', user_font_size='22sp')
            add_btn.bind(on_release=lambda inst, sid=s_id: self.show_add_to_playlist_dialog(sid))
            del_btn = MDIconButton(icon='trash-can-outline', user_font_size='22sp', theme_text_color='Custom', text_color=(1,0.4,0.4,1))
            del_btn.bind(on_release=lambda inst, sid=s_id: (self.delete_song(sid), self.load_playlist_from_db(self.active_playlist_id)))
            row.add_widget(btn)
            row.add_widget(add_btn)
            row.add_widget(del_btn)
            container.add_widget(row)
        conn.close()
        self.active_playlist_id = -1 if playlist_id is None else playlist_id

    def get_playlists(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM playlists")
        rows = cursor.fetchall()
        conn.close()
        return [(r[0], r[1]) for r in rows]

    def show_playlists_popup(self):
        content = BoxLayout(orientation='vertical', spacing=8, padding=10)
        all_btn = Button(text='All Songs', size_hint_y=None, height=44)
        all_btn.bind(on_release=lambda *a: (popup.dismiss(), self.load_playlist_from_db(-1)))
        content.add_widget(all_btn)
        for pid, name in self.get_playlists():
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=44)
            label_btn = Button(text=name, background_color=(0,0,0,0), color=(1,1,1,1))
            label_btn.bind(on_release=lambda inst, p=pid: (popup.dismiss(), self.load_playlist_from_db(p)))
            del_btn = MDIconButton(icon='trash-can-outline', user_font_size='20sp', theme_text_color='Custom', text_color=(1,0.4,0.4,1))
            del_btn.bind(on_release=lambda inst, p=pid: (popup.dismiss(), self.delete_playlist(p), Clock.schedule_once(lambda dt: self.show_playlists_popup(), 0.05)))
            row.add_widget(label_btn)
            row.add_widget(del_btn)
            content.add_widget(row)
        popup = Popup(title='Choose Playlist', content=content, size_hint=(0.8, 0.6))
        popup.open()

    def song_in_playlist(self, song_id, playlist_id):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM playlist_songs WHERE playlist_id = ? AND song_id = ?', (playlist_id, song_id))
        found = cursor.fetchone() is not None
        conn.close()
        return found

    def add_song_to_playlist(self, song_id, playlist_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('INSERT OR IGNORE INTO playlist_songs (playlist_id, song_id) VALUES (?, ?)', (playlist_id, song_id))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def remove_song_from_playlist(self, song_id, playlist_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM playlist_songs WHERE playlist_id = ? AND song_id = ?', (playlist_id, song_id))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def delete_playlist(self, playlist_id):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('DELETE FROM playlist_songs WHERE playlist_id = ?', (playlist_id,))
            cursor.execute('DELETE FROM playlists WHERE id = ?', (playlist_id,))
            conn.commit()
            conn.close()
        except Exception:
            pass

    def show_add_to_playlist_dialog(self, song_id):
        content = BoxLayout(orientation='vertical', spacing=8, padding=10)
        for pid, name in self.get_playlists():
            in_pl = self.song_in_playlist(song_id, pid)
            label = f"{name} — {'Remove' if in_pl else 'Add'}"
            row = BoxLayout(orientation='horizontal', size_hint_y=None, height=44)
            b = Button(text=label, size_hint_y=None, height=44, background_color=(0,0,0,0), color=(1,1,1,1))
            def _cb(inst, p=pid, sid=song_id, present=in_pl):
                if present:
                    self.remove_song_from_playlist(sid, p)
                else:
                    self.add_song_to_playlist(sid, p)
                popup.dismiss()
                self.load_playlist_from_db(self.active_playlist_id)
            b.bind(on_release=_cb)
            row.add_widget(b)
            content.add_widget(row)
        popup = Popup(title='Add / Remove Playlist', content=content, size_hint=(0.8, 0.6))
        popup.open()

    def play_audio(self, song_id, title, artist, path, cover):
        try:
            if self.sound:
                try:
                    self.sound.stop()
                except Exception:
                    pass
            self.current_song_id = song_id
            try:
                self.current_index = next(i for i, s in enumerate(self.song_list) if s[0] == song_id)
            except StopIteration:
                self.current_index = -1
            self.current_song_title = title
            self.current_artist = artist
            self.current_cover_image = cover if cover else "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?w=500"

            # If we receive a content:// URI - try to copy it first
            play_path = path
            if isinstance(play_path, str) and play_path.startswith('content://'):
                play_path = self._copy_content_uri_to_file(play_path, 'music')

            if not isinstance(play_path, str) or not os.path.exists(play_path):
                try:
                    toast('Audio file not available')
                except Exception:
                    pass
                return

            self.sound = SoundLoader.load(play_path)
            if not self.sound:
                try:
                    toast('Unable to load audio file')
                except Exception:
                    pass
                return

            self.song_length = self.sound.length or 0
            self.total_time = self.format_time(self.song_length)
            self.song_pos = 0
            self.current_time = self.format_time(0)
            self._play_offset = 0.0
            self._play_start_time = time.time()
            try:
                self.sound.play()
            except Exception:
                try:
                    toast('Playback failed')
                except Exception:
                    pass
                return
            self.playback_state = "play"
            Clock.schedule_once(lambda dt: self.wait_for_length(), 0.05)
        except Exception:
            # Catch-all to prevent APK crash from unexpected issues
            try:
                toast('Error playing audio')
            except Exception:
                pass
            return

    def toggle_playback(self):
        if not self.sound:
            return
        if self.playback_state == "play":
            if self._play_start_time is not None:
                elapsed = time.time() - self._play_start_time
                self._play_offset = (self._play_offset or 0.0) + elapsed
                self._play_start_time = None
            try:
                self.sound.stop()
            except Exception:
                pass
            self.playback_state = "stop"
        else:
            try:
                self.sound.play()
            except Exception:
                pass
            self._play_start_time = time.time()
            try:
                if getattr(self, '_play_offset', 0):
                    self.sound.seek(self._play_offset)
            except Exception:
                pass
            self.playback_state = "play"

    def next_track(self):
        if not self.song_list:
            return
        if self.repeat_mode == 'one' and self.current_index != -1:
            if self.sound:
                self.sound.seek(0)
                self.sound.play()
            return
        if self.shuffle_enabled and len(self.song_list) > 1:
            choices = list(range(len(self.song_list)))
            if self.current_index in choices:
                choices.remove(self.current_index)
            new_index = random.choice(choices)
        else:
            new_index = self.current_index + 1 if self.current_index + 1 < len(self.song_list) else -1
        if new_index == -1:
            if self.repeat_mode == 'all' and self.song_list:
                new_index = 0
            else:
                if self.sound:
                    self.sound.stop()
                self.playback_state = 'stop'
                return
        sid, title, artist, path, cover = self.song_list[new_index]
        self.play_audio(sid, title, artist, path, cover)

    def prev_track(self):
        if not self.song_list:
            return
        if self.shuffle_enabled and len(self.song_list) > 1:
            new_index = random.randrange(len(self.song_list))
        else:
            new_index = self.current_index - 1 if self.current_index - 1 >= 0 else (len(self.song_list) - 1 if self.repeat_mode == 'all' else 0)
        sid, title, artist, path, cover = self.song_list[new_index]
        self.play_audio(sid, title, artist, path, cover)

    def toggle_shuffle(self):
        self.shuffle_enabled = not self.shuffle_enabled
        try:
            toast("Shuffle On" if self.shuffle_enabled else "Shuffle Off")
        except Exception:
            pass

    def toggle_repeat(self):
        if self.repeat_mode == 'off':
            self.repeat_mode = 'all'
            try:
                toast("Repeat: All")
            except Exception:
                pass
        elif self.repeat_mode == 'all':
            self.repeat_mode = 'one'
            try:
                toast("Repeat: One")
            except Exception:
                pass
        else:
            self.repeat_mode = 'off'
            try:
                toast("Repeat: Off")
            except Exception:
                pass

    def open_cover_manager(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, title, artist FROM songs")
        rows = cursor.fetchall()
        conn.close()
        if not rows:
            popup = Popup(title="No Songs", content=Label(text="No songs available. Please add songs first."), size_hint=(0.6, 0.3))
            popup.open()
            return
        content = BoxLayout(orientation='vertical')
        scroll = ScrollView()
        list_layout = BoxLayout(orientation='vertical', size_hint_y=None, spacing=10, padding=10)
        list_layout.bind(minimum_height=list_layout.setter('height'))
        for s_id, title, artist in rows:
            btn = Button(text=f"{title} - {artist}", size_hint_y=None, height=44)
            def _on_select(inst, sid=s_id):
                song_select_popup.dismiss()
                self.choose_cover_for_song(sid)
            btn.bind(on_release=_on_select)
            list_layout.add_widget(btn)
        scroll.add_widget(list_layout)
        content.add_widget(scroll)
        song_select_popup = Popup(title="Select Song to Add Cover", content=content, size_hint=(0.9, 0.8))
        song_select_popup.open()

    def choose_cover_for_song(self, song_id):
        # On Android use plyer's filechooser (returns paths or content URIs).
        if platform == 'android':
            try:
                from plyer import filechooser
                def _on_selection(selection):
                    if selection:
                        sel = selection[0]
                        try:
                            if sel.startswith('content://'):
                                sel = self._copy_content_uri_to_file(sel, 'covers')
                            else:
                                sel = self.copy_file_to_user_dir(sel, 'covers')
                        except Exception:
                            pass
                        self.update_song_cover(song_id, sel)
                # Request images
                filechooser.open_file(on_selection=_on_selection, filters=['image/*'])
                return
            except Exception:
                pass
        # Fallback for desktop and other platforms
        content = BoxLayout(orientation='vertical')
        file_chooser = FileChooserIconView(filters=['*.png', '*.jpg', '*.jpeg'])
        btn_layout = BoxLayout(size_hint_y=None, height=50)
        select_btn = Button(text="SELECT COVER", background_color=(0.35, 0.2, 0.2, 1))
        btn_layout.add_widget(select_btn)
        content.add_widget(file_chooser)
        content.add_widget(btn_layout)
        popup = Popup(title="Select Cover Image", content=content, size_hint=(0.9, 0.8))
        def on_select(instance):
            if file_chooser.selection:
                sel = file_chooser.selection[0]
                try:
                    sel = self.copy_file_to_user_dir(sel, 'covers')
                except Exception:
                    pass
                self.update_song_cover(song_id, sel)
                popup.dismiss()
        select_btn.bind(on_release=on_select)
        popup.open()

    def update_song_cover(self, song_id, cover_path):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE songs SET cover_path = ? WHERE id = ?", (cover_path, song_id))
        conn.commit()
        conn.close()
        self.load_playlist_from_db()
        if getattr(self, 'current_song_id', None) == song_id:
            self.current_cover_image = cover_path

    def open_file_manager(self):
        # Use plyer filechooser on Android which handles storage and content URIs
        if platform == 'android':
            try:
                from plyer import filechooser
                def _on_selection(selection):
                    if selection:
                        sel = selection[0]
                        try:
                            if sel.startswith('content://'):
                                sel = self._copy_content_uri_to_file(sel, 'music')
                            else:
                                sel = self.copy_file_to_user_dir(sel, 'music')
                        except Exception:
                            pass
                        self.add_song_to_db(sel)
                filechooser.open_file(on_selection=_on_selection, filters=['audio/*'])
                return
            except Exception:
                pass
        # Fallback for desktop
        content = BoxLayout(orientation='vertical')
        file_chooser = FileChooserIconView(filters=['*.mp3'])
        btn_layout = BoxLayout(size_hint_y=None, height=50)
        select_btn = Button(text="SELECT MP3", background_color=(0.35, 0.2, 0.2, 1))
        btn_layout.add_widget(select_btn)
        content.add_widget(file_chooser)
        content.add_widget(btn_layout)
        popup = Popup(title="Select Music File", content=content, size_hint=(0.95, 0.9) if platform == 'android' else (0.9, 0.8))
        def on_select(instance):
            if file_chooser.selection:
                self.add_song_to_db(file_chooser.selection[0])
                popup.dismiss()
        select_btn.bind(on_release=on_select)
        popup.open()

    def add_song_to_db(self, full_path):
        # Ensure we have a usable filesystem path for Android content URIs
        dest_path = full_path
        try:
            if isinstance(full_path, str) and full_path.startswith('content://'):
                dest_path = self._copy_content_uri_to_file(full_path, 'music')
            else:
                dest_path = self.copy_file_to_user_dir(full_path, 'music')
        except Exception:
            dest_path = full_path

        # Verify file exists and is accessible
        if not isinstance(dest_path, str) or not os.path.exists(dest_path):
            try:
                toast('Failed to add song: file not available')
            except Exception:
                pass
            return

        filename = os.path.basename(dest_path)
        title = filename.replace('.mp3', '')
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        default_cover = "https://images.unsplash.com/photo-1614613535308-eb5fbd3d2c17?w=500"
        cursor.execute("INSERT INTO songs (title, artist, path, cover_path) VALUES (?, ?, ?, ?)", (title, "Local File", dest_path, default_cover))
        conn.commit()
        conn.close()
        self.load_playlist_from_db()

    def copy_file_to_user_dir(self, src, folder):
        dest_dir = os.path.join(self.user_data_dir, folder)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, os.path.basename(src))
        shutil.copy(src, dest)
        return dest

    def _copy_content_uri_to_file(self, src_uri, folder):
        """Copy a content:// URI (Android) to the app user_data_dir and return local path.

        This is defensive: it attempts to query display name and read the input stream.
        On any failure it returns the original URI and shows a toast so the user knows.
        """
        if not src_uri or not src_uri.startswith('content://') or platform != 'android':
            return src_uri
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            currentActivity = PythonActivity.mActivity
            content_resolver = currentActivity.getContentResolver()
            Uri = autoclass('android.net.Uri')
            uri = Uri.parse(src_uri)

            # Try to get a display name from the content provider
            name = None
            try:
                cursor = content_resolver.query(uri, None, None, None, None)
                if cursor and cursor.moveToFirst():
                    # Try common column names
                    for col_name in ('_display_name', 'display_name', 'name'):
                        idx = cursor.getColumnIndex(col_name)
                        if idx != -1:
                            name = cursor.getString(idx)
                            break
                if cursor:
                    try:
                        cursor.close()
                    except Exception:
                        pass
            except Exception:
                name = None

            # Fallback name
            if not name:
                name = src_uri.split('/')[-1] or 'file'

            dest_dir = os.path.join(self.user_data_dir, folder)
            os.makedirs(dest_dir, exist_ok=True)

            # Ensure unique filename
            dest = os.path.join(dest_dir, name)
            base, ext = os.path.splitext(dest)
            counter = 1
            while os.path.exists(dest):
                dest = f"{base}_{counter}{ext}"
                counter += 1

            # Open and copy stream in a defensive manner
            input_stream = None
            try:
                input_stream = content_resolver.openInputStream(uri)
                if not input_stream:
                    try:
                        toast('Unable to access selected file')
                    except Exception:
                        pass
                    return src_uri
                with open(dest, 'wb') as out_f:
                    # Try reading in chunks; handle Java byte[] or Python bytes
                    while True:
                        try:
                            chunk = input_stream.read(8192)
                        except Exception:
                            # some streams may not support chunked reads; try read() once
                            try:
                                chunk = input_stream.read()
                            except Exception:
                                chunk = None
                        if not chunk:
                            break
                        # chunk could be a Java byte[]; convert if needed
                        try:
                            out_f.write(bytes(chunk))
                        except Exception:
                            try:
                                out_f.write(chunk)
                            except Exception:
                                pass
            finally:
                try:
                    if input_stream:
                        input_stream.close()
                except Exception:
                    pass

            return dest
        except Exception as e:
            try:
                toast('Error while copying file to app storage')
            except Exception:
                pass
            return src_uri

    def show_playlist_dialog(self):
        content = BoxLayout(orientation='vertical', padding=10, spacing=10)
        self.playlist_input = MDTextField(hint_text="Enter Playlist Name", mode="rectangle")
        save_btn = Button(text="CREATE", background_color=(0.45, 0.3, 0.3, 1), size_hint_y=None, height=50)
        content.add_widget(self.playlist_input)
        content.add_widget(save_btn)
        popup = Popup(title="New Playlist", content=content, size_hint=(0.95, 0.28) if platform == 'android' else (0.8, 0.4))
        save_btn.bind(on_release=lambda *a: self.save_playlist_to_db(popup))
        popup.open()

    def save_playlist_to_db(self, popup):
        name = self.playlist_input.text
        if name.strip():
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("INSERT INTO playlists (name) VALUES (?)", (name,))
            conn.commit()
            conn.close()
            popup.dismiss()

    def attempt_login(self, username, password):
        if not username or not password:
            try:
                toast("Please enter username and password")
            except Exception:
                pass
            try:
                self.root.get_screen('login').ids.msg.text = "Please enter username and password"
            except Exception:
                pass
            return
        import hashlib
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username = ? AND password = ?", (username, pwd_hash))
        r = cursor.fetchone()
        conn.close()
        if r:
            self.current_user = username
            try:
                self.set_profile_name(username)
            except Exception:
                pass
            try:
                toast("Login successful")
            except Exception:
                pass
            try:
                self.root.current = 'player'
            except Exception:
                pass
            self.load_playlist_from_db()
        else:
            try:
                self.root.get_screen('login').ids.msg.text = "Invalid username or password"
            except Exception:
                pass
            try:
                toast("Invalid username or password")
            except Exception:
                pass

    def register_user(self, username, password):
        if not username or not password:
            try:
                toast("Please enter username and password")
            except Exception:
                pass
            return
        import hashlib
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, pwd_hash))
            conn.commit()
            conn.close()
            try:
                toast("Registration successful. Please log in.")
            except Exception:
                pass
            try:
                self.root.get_screen('login').ids.msg.text = "Registered. Please login."
            except Exception:
                pass
        except Exception:
            try:
                toast("Registration failed (username may already exist)")
            except Exception:
                pass

    def set_profile_name(self, username):
        if username:
            self.profile_display_name = username
            l = len(username)
            if l <= 10:
                self.profile_name_font_size = dp(28)
            elif l <= 20:
                self.profile_name_font_size = dp(22)
            else:
                self.profile_name_font_size = dp(18)
        else:
            self.profile_display_name = "Not logged in"
            self.profile_name_font_size = dp(20)

    def logout(self):
        self.current_user = ""
        try:
            self.set_profile_name("")
        except Exception:
            pass
        try:
            toast("Logged out")
        except Exception:
            pass
        try:
            self.root.current = 'login'
        except Exception:
            pass

if __name__ == '__main__':
    MusicApp().run()