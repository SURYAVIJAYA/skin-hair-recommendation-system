import tkinter as tk
import hashlib
import json
import os
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import requests
from werkzeug.serving import make_server

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None


APP_DIR = Path(__file__).resolve().parent
USERS_PATH = APP_DIR / "users.json"
DATASET_DIR = APP_DIR / "dataset"
SKIN_IMAGE_DIR = DATASET_DIR / "skin"
UI_ASSET_DIR = APP_DIR / "assets" / "ui"
CARD_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:5000")
REQUEST_TIMEOUT = 20
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5000


HAIR_OPTIONS = {
    "main_concern": ["Hair Fall", "Dandruff / Itchy Scalp", "Dry & Frizzy Hair", "Oily Scalp", "Hair Thinning"],
    "age_group": ["Below 18", "18-25", "26-35", "36-50", "Above 50"],
    "natural_hair_type": ["Straight", "Wavy", "Curly", "Thick / Coarse", "Fine"],
    "wash_frequency": ["Daily", "Alternate days", "Twice a week", "Once a week"],
    "oil_usage": ["Yes (regularly)", "Sometimes", "No"],
    "previous_treatment": ["No", "Hair coloring / bleaching", "Keratin / smoothening / rebonding", "Medical treatments (hair fall treatment)"],
}

SKIN_OPTIONS = {
    "skin_type": ["Oily", "Dry", "Normal", "Combination", "Sensitive"],
    "age_group": ["All ages", "Below 18", "18-25", "26-35", "36-50", "Above 50"],
    "past_treatments": ["No", "Creams / Ointments", "Clinical Treatments", "Oral Medications"],
    "sun_exposure": ["Low", "Medium", "High"],
    "water_intake": ["Low", "Medium", "High"],
    "food_habit": ["Spicy", "Dairy", "Junk", "Balanced Diet"],
}

SKIN_CONCERNS = [
    "Acne", "Pigmentation", "Dark Spots", "Blackheads", "Whiteheads",
    "Pimples", "Dryness", "Pores", "Less Glow"
]

FIELD_LABELS = {
    "main_concern": "Main concern",
    "age_group": "Age group",
    "natural_hair_type": "Natural hair type",
    "wash_frequency": "Wash frequency",
    "oil_usage": "Oil usage",
    "previous_treatment": "Previous treatment",
    "skin_type": "Skin type",
    "past_treatments": "Past treatments",
    "lifestyle_factors": "Lifestyle factors",
}

COLORS = {
    "bg": "#050505",
    "surface": "#0c0c0c",
    "surface_alt": "#11100d",
    "ink": "#f8f4ea",
    "muted": "#d8d0c6",
    "line": "#9f7a26",
    "primary": "#d9a63a",
    "primary_dark": "#f1c34e",
    "accent": "#fff2c6",
    "hair": "#c9942f",
    "skin": "#f1c34e",
    "result_bg": "#0f0f0f",
}



class CareChatbot(ttk.Frame):
    def __init__(self, parent, title, questions, done_callback, app_ref):
        super().__init__(parent)
        self.app_ref = app_ref
        self.title = title
        self.questions = questions
        self.done_callback = done_callback
        self.answers = {}
        self.current_q = 0
        
        # Header
        header = tk.Frame(self, bg="#ffffff", padx=20, pady=15)
        header.pack(fill="x")
        tk.Label(header, text=title, bg="#ffffff", fg="#18251f", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(header, text="Please answer the following questions.", bg="#ffffff", fg="#63726b", font=("Segoe UI", 10)).pack(anchor="w")
        
        # Canvas for scrollable chat
        self.canvas = tk.Canvas(self, bg="#f4f7f5", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#f4f7f5")
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        # Area for current options
        self.options_frame = tk.Frame(self.scrollable_frame, bg="#f4f7f5", pady=10)
        
        self._next_question()

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    def _append_message(self, sender, text):
        msg_frame = tk.Frame(self.scrollable_frame, bg="#f4f7f5", pady=8, padx=10)
        msg_frame.pack(fill="x", anchor="n")
        
        if sender == "Bot":
            bubble = tk.Frame(msg_frame, bg="#ffffff", padx=15, pady=10, relief="flat")
            bubble.pack(side="left", anchor="w", fill="x", expand=False)
            lbl = tk.Label(bubble, text=text, bg="#ffffff", fg="#18251f", font=("Segoe UI", 11), justify="left", wraplength=450)
            lbl.pack(anchor="w")
        else:
            bubble = tk.Frame(msg_frame, bg="#dcf8c6", padx=15, pady=10, relief="flat")
            bubble.pack(side="right", anchor="e", expand=False)
            lbl = tk.Label(bubble, text=text, bg="#dcf8c6", fg="#18251f", font=("Segoe UI", 11), justify="left", wraplength=450)
            lbl.pack(anchor="e")
            
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)
        
    def _next_question(self):
        # Move options frame to bottom
        self.options_frame.pack_forget()
        for widget in self.options_frame.winfo_children():
            widget.destroy()
            
        if self.current_q >= len(self.questions):
            self._append_message("Bot", "Thank you! Generating your recommendation...")
            self.done_callback(self.answers)
            return

        q = self.questions[self.current_q]
        self._append_message("Bot", q["label"])
        
        self.options_frame.pack(fill="x", anchor="n", padx=10)
        
        if q["field"] == "image":
            btn1 = tk.Button(self.options_frame, text="Upload Skin Image", font=("Segoe UI", 11), bg="#ffffff", fg="#1f6f5b", activebackground="#edf4f1", relief="solid", bd=1, cursor="hand2", command=self._upload_image)
            btn1.pack(fill="x", pady=4, padx=20)
            btn2 = tk.Button(self.options_frame, text="Skip", font=("Segoe UI", 11), bg="#ffffff", fg="#1f6f5b", activebackground="#edf4f1", relief="solid", bd=1, cursor="hand2", command=lambda: self._handle_answer("skip", "Skipped image upload"))
            btn2.pack(fill="x", pady=4, padx=20)
        elif q["field"] == "allergic_ingredients":
            entry = ttk.Entry(self.options_frame, font=("Segoe UI", 11))
            entry.pack(fill="x", pady=4, padx=20)
            btn = tk.Button(self.options_frame, text="Send", font=("Segoe UI", 11, "bold"), bg="#1f6f5b", fg="#ffffff", activebackground="#155243", activeforeground="#ffffff", relief="flat", cursor="hand2", command=lambda: self._handle_answer(entry.get(), entry.get() or "None"))
            btn.pack(fill="x", pady=4, padx=20)
        elif q.get("multi"):
            self.vars = []
            for opt in q["options"]:
                var = tk.BooleanVar()
                self.vars.append((opt, var))
                chk = tk.Checkbutton(self.options_frame, text=opt, variable=var, bg="#f4f7f5", font=("Segoe UI", 11), activebackground="#f4f7f5", cursor="hand2")
                chk.pack(anchor="w", padx=20)
                
            def on_submit():
                sel_vals = [opt for opt, var in self.vars if var.get()]
                if not sel_vals:
                    from tkinter import messagebox
                    messagebox.showwarning("Warning", "Select at least one option!")
                    return
                self._handle_answer(",".join(sel_vals), ", ".join(sel_vals))
            btn = tk.Button(self.options_frame, text="Confirm Selection", font=("Segoe UI", 11, "bold"), bg="#1f6f5b", fg="#ffffff", activebackground="#155243", activeforeground="#ffffff", relief="flat", cursor="hand2", command=on_submit)
            btn.pack(fill="x", pady=10, padx=20)
        else:
            for opt in q["options"]:
                btn = tk.Button(self.options_frame, text=opt, font=("Segoe UI", 11), bg="#ffffff", fg="#1f6f5b", activebackground="#edf4f1", relief="solid", bd=1, cursor="hand2", command=lambda o=opt: self._handle_answer(o, o))
                btn.pack(fill="x", pady=4, padx=20)
                
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def _upload_image(self):
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(
            title='Choose skin image',
            filetypes=[('Image files', '*.jpg *.jpeg *.png *.webp'), ('All files', '*.*')],
        )
        if file_path:
            self._handle_answer(file_path, '[Uploaded Image]')

    def _handle_answer(self, value, display_text):
        self._append_message('You', display_text)
        q = self.questions[self.current_q]
        if value != 'skip':
            self.answers[q['field']] = value
        self.current_q += 1
        self._next_question()

class RecommendationDesktopApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title('glow vth flow')
        self.geometry('1120x896')
        self.minsize(920, 736)
        
        try:
            self.state('zoomed')
        except tk.TclError:
            self.attributes('-zoomed', True)

        self.hair_fields = {}
        self.skin_fields = {}
        self.skin_image_path = tk.StringVar(value='')
        self._image_refs = []
        self.current_user = None

        self.configure(bg=COLORS['bg'])
        self._configure_styles()
        self._build_intro_page()

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TFrame', background=COLORS['bg'])
        style.configure('Panel.TFrame', background=COLORS['surface'], borderwidth=1, relief='solid')
        style.configure('Soft.TFrame', background=COLORS['surface_alt'])
        style.configure('TLabel', background=COLORS['bg'], foreground=COLORS['ink'], font=('Segoe UI', 10))
        style.configure('Title.TLabel', background=COLORS['bg'], foreground=COLORS['ink'], font=('Segoe UI', 22, 'bold'))
        style.configure('Hero.TLabel', background=COLORS['surface'], foreground=COLORS['ink'], font=('Segoe UI', 24, 'bold'))
        style.configure('Subtitle.TLabel', background=COLORS['bg'], foreground=COLORS['muted'], font=('Segoe UI', 10))
        style.configure('Panel.TLabel', background=COLORS['surface'], foreground=COLORS['ink'], font=('Segoe UI', 10))
        style.configure('Muted.Panel.TLabel', background=COLORS['surface'], foreground=COLORS['muted'], font=('Segoe UI', 9))
        style.configure('Soft.TLabel', background=COLORS['surface_alt'], foreground=COLORS['ink'], font=('Segoe UI', 10))
        style.configure('Metric.TLabel', background=COLORS['surface_alt'], foreground=COLORS['primary_dark'], font=('Segoe UI', 15, 'bold'))
        style.configure('TButton', font=('Segoe UI', 10, 'bold'), padding=(14, 9))
        style.configure('Primary.TButton', font=('Segoe UI', 10, 'bold'), padding=(16, 10), foreground=COLORS['bg'], background=COLORS['primary'], bordercolor=COLORS['primary'])
        style.map('Primary.TButton', background=[('active', COLORS['primary_dark'])], foreground=[('active', COLORS['bg'])])
        style.configure('Ghost.TButton', font=('Segoe UI', 10, 'bold'), padding=(12, 8), foreground=COLORS['primary_dark'], background=COLORS['surface'], bordercolor=COLORS['line'])
        style.map('Ghost.TButton', background=[('active', COLORS['surface_alt'])], foreground=[('active', COLORS['accent'])])
        style.configure('TCombobox', padding=(8, 6))
        style.configure('TNotebook', background=COLORS['bg'], borderwidth=0)
        style.configure('TNotebook.Tab', font=('Segoe UI', 10, 'bold'), padding=(18, 10))
        style.configure('TEntry', padding=(8, 6))

    def _reset_images(self):
        self._image_refs = []

    def _load_photo(self, image_path, size, crop=False, pad=True):
        if Image is None or ImageTk is None or not image_path or not Path(image_path).exists():
            return None

        try:
            from PIL import ImageOps
            image = Image.open(image_path).convert("RGB")
            if crop:
                if hasattr(Image, 'Resampling'):
                    resample = Image.Resampling.LANCZOS
                else:
                    resample = Image.LANCZOS
                    
                if crop == "top":
                    centering = (0.5, 0.0)
                else:
                    centering = (0.5, 0.5)
                    
                canvas = ImageOps.fit(image, size, method=resample, centering=centering)
            else:
                image.thumbnail(size)
                if pad:
                    bg_color = image.getpixel((0, 0))
                    canvas = Image.new("RGB", size, bg_color)
                    offset = ((size[0] - image.width) // 2, (size[1] - image.height) // 2)
                    canvas.paste(image, offset)
                else:
                    canvas = image
            photo = ImageTk.PhotoImage(canvas)
        except Exception:
            return None

        self._image_refs.append(photo)
        return photo

    def _sample_skin_image(self, concern=None):
        search_dirs = []
        if concern:
            search_dirs.append(SKIN_IMAGE_DIR / concern)
        if SKIN_IMAGE_DIR.exists():
            search_dirs.extend(path for path in SKIN_IMAGE_DIR.iterdir() if path.is_dir())

        for folder in search_dirs:
            if not folder.exists():
                continue
            for image_path in folder.iterdir():
                if image_path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                    return image_path
        return None

    def _ui_images(self):
        if not UI_ASSET_DIR.exists():
            return []
        return sorted(
            [
                image_path
                for image_path in UI_ASSET_DIR.iterdir()
                if image_path.is_file() and image_path.suffix.lower() in CARD_IMAGE_EXTENSIONS
            ],
            key=lambda path: path.name.lower(),
        )

    def _ui_image(self, image_names, fallback_index=None):
        for image_name in image_names:
            for extension in CARD_IMAGE_EXTENSIONS:
                image_path = UI_ASSET_DIR / f"{image_name}{extension}"
                if image_path.exists():
                    return image_path

        images = self._ui_images()
        if fallback_index is not None and len(images) > fallback_index:
            return images[fallback_index]
        return None

    def _card_image_for_title(self, title):
        title_key = str(title or "").lower()
        if "skin" in title_key:
            return self._ui_image(("skin-care", "skin", "left"), fallback_index=0)
        if "hair" in title_key:
            return self._ui_image(("hair-care", "hair", "right"), fallback_index=1)
        return None

    def _clear_window(self):
        self._keep_full_screen()
        self._reset_images()
        for widget in self.winfo_children():
            widget.destroy()

    def _keep_full_screen(self):
        try:
            self.state('zoomed')
        except tk.TclError:
            self.attributes('-zoomed', True)

    @staticmethod
    def _normalize_username(username):
        return str(username or "").strip().lower()

    @staticmethod
    def _hash_password(password, salt):
        return hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()

    def _load_users(self):
        if not USERS_PATH.exists():
            return {}
        try:
            with USERS_PATH.open("r", encoding="utf-8") as users_file:
                data = json.load(users_file)
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save_users(self, users):
        with USERS_PATH.open("w", encoding="utf-8") as users_file:
            json.dump(users, users_file, indent=2)

    def _current_username(self):
        if not self.current_user:
            return ""
        return self.current_user.get("username", "")

    def _analysis_history(self):
        username = self._current_username()
        if not username:
            return []
        users = self._load_users()
        history = users.get(username, {}).get("analysis_history", [])
        return history if isinstance(history, list) else []

    def _record_analysis(self, analysis_type, label, score=None):
        username = self._current_username()
        if not username:
            return

        users = self._load_users()
        user = users.get(username)
        if not user:
            return

        history = user.setdefault("analysis_history", [])
        if not isinstance(history, list):
            history = []
            user["analysis_history"] = history

        history.insert(
            0,
            {
                "type": analysis_type,
                "label": label,
                "score": score,
                "date": datetime.now().strftime("%b %d, %Y"),
                "timestamp": datetime.now().isoformat(),
            },
        )
        try:
            self._save_users(users)
        except OSError:
            pass

    @staticmethod
    def _draw_round_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
        points = [
            x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
            x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
            x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    def _draw_sidebar(self, canvas, w, h, active_tab=None):
        # Base reference size 1536x1024
        ref_w, ref_h = 1536, 1024
        scale = min(w / ref_w, h / ref_h)
        sidebar_w = int(315 * scale)
        
        # Sidebar background
        canvas.create_rectangle(0, 0, sidebar_w, h, fill="#050505", outline="")
        
        # Logo (Woman Profile)
        logo_path = UI_ASSET_DIR / "custom_profile_icon.png"
        if not logo_path.exists():
            logo_path = UI_ASSET_DIR / "sidebar_logo.png"
            
        logo_size = int(180 * scale)
        logo_y = int(40 * scale)
        if logo_path.exists():
            img = self._load_photo(logo_path, (logo_size, logo_size))
            if img:
                canvas.create_image(sidebar_w // 2, logo_y + logo_size // 2, image=img)
        
        # Branding Text
        brand_y = logo_y + logo_size + int(24 * scale)
        canvas.create_text(sidebar_w // 2, brand_y, text="Glow vth Flow", font=("Georgia", int(28 * scale), "bold"), fill="#f1c34e")
        canvas.create_text(sidebar_w // 2, brand_y + int(42 * scale), text="Recommendation System", font=("Segoe UI", int(14 * scale)), fill="#d9c698")
        
        # Golden Divider
        div_y = brand_y + int(80 * scale)
        canvas.create_line(int(40 * scale), div_y, sidebar_w - int(40 * scale), div_y, fill="#9f7a26", width=1)
        
        # Navigation items
        items = [
            ("Dashboard", "dashboard", "⌂"),
            ("Skin Analysis", "sidebar_skin", "☺"),
            ("Hair Analysis", "sidebar_hair", "🌿"),
            ("History Reports", "history", "📋"),
            ("Profile", "profile", "👤"),
            ("Logout", "logout", "↪")
        ]
        
        nav_y = div_y + int(35 * scale)
        item_h = int(62 * scale)
        hitboxes = {}
        
        for i, (label, key, icon) in enumerate(items):
            y = nav_y + i * item_h
            rect = (int(15 * scale), y, sidebar_w - int(15 * scale), y + item_h)
            hitboxes[key] = rect
            
            is_active = (key == active_tab)
            if is_active:
                self._draw_round_rect(canvas, rect[0], rect[1], rect[2], rect[3], radius=10, fill="#1a1710", outline="#f1c34e")
            
            # Icon and Text
            canvas.create_text(int(55 * scale), y + item_h // 2, text=icon, font=("Segoe UI", int(22 * scale)), fill="#f1c34e")
            canvas.create_text(int(95 * scale), y + item_h // 2, text=label, font=("Segoe UI", int(18 * scale)), 
                               fill="#f1c34e" if is_active else "#ffffff", anchor="w")
            
        # Bottom Mortar & Pestle
        bottom_path = UI_ASSET_DIR / "sidebar_bottom.png"
        if bottom_path.exists():
            img_w = sidebar_w
            img_h = int(240 * scale)
            img = self._load_photo(bottom_path, (img_w, img_h))
            if img:
                canvas.create_image(sidebar_w // 2, h - img_h // 2, image=img)
                
        return hitboxes

    def _show_settings_page(self):
        messagebox.showinfo("Settings", "Account settings and preferences coming soon!")

    @staticmethod
    def _format_missing_fields(fields):
        if len(fields) == 1:
            return fields[0]
        if len(fields) == 2:
            return f"{fields[0]} and {fields[1]}"
        return f"{', '.join(fields[:-1])}, and {fields[-1]}"

    def _build_intro_page(self):
        self._clear_window()
        self.current_user = None

        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        intro_path = UI_ASSET_DIR / "intro_start_page.jpeg"
        reference_size = (1280, 731)
        canvas._intro_hitboxes = {}

        def _ref_rect(w, h, rect):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            render_w = src_w * scale
            render_h = src_h * scale
            offset_x = (w - render_w) / 2
            offset_y = (h - render_h) / 2
            x1, y1, x2, y2 = rect
            return (
                offset_x + x1 * scale,
                offset_y + y1 * scale,
                offset_x + x2 * scale,
                offset_y + y2 * scale,
            )

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_click(event):
            start_box = getattr(canvas, "_intro_hitboxes", {}).get("start")
            if start_box and _inside(start_box, event.x, event.y):
                self._build_home_page()

        def _on_motion(event):
            start_box = getattr(canvas, "_intro_hitboxes", {}).get("start")
            canvas.configure(cursor="hand2" if start_box and _inside(start_box, event.x, event.y) else "")

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")

            if Image is not None and ImageTk is not None and intro_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps
                    source = Image.open(intro_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS

                    bg_canvas = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_canvas = bg_canvas.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_canvas.size, "#030302")
                    bg_canvas = Image.blend(bg_canvas, bg_overlay, 0.62)

                    page_image = source.copy()
                    page_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    offset = ((max(w, 1) - page_image.width) // 2, (max(h, 1) - page_image.height) // 2)

                    bg_canvas.paste(page_image, offset)
                    self._intro_start_photo = ImageTk.PhotoImage(bg_canvas)
                    canvas.create_image(0, 0, image=self._intro_start_photo, anchor="nw")
                except Exception:
                    canvas.create_text(w / 2, h / 2, text="HerbalSense", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")
            else:
                canvas.create_text(w / 2, h / 2, text="HerbalSense", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")

            canvas._intro_hitboxes = {
                "start": _ref_rect(w, h, (430, 590, 850, 690)),
            }

        canvas.bind("<Button-1>", _on_click)
        canvas.bind("<Motion>", _on_motion)
        canvas.bind("<Configure>", _on_resize)

    def _build_home_page(self):
        self._clear_window()
        self.current_user = None

        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        start_page_path = UI_ASSET_DIR / "home_start_page.png"
        reference_size = (1024, 1536)
        canvas._home_hitboxes = {}

        def _ref_rect(w, h, rect):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            render_w = src_w * scale
            render_h = src_h * scale
            offset_x = (w - render_w) / 2
            offset_y = (h - render_h) / 2
            x1, y1, x2, y2 = rect
            return (
                offset_x + x1 * scale,
                offset_y + y1 * scale,
                offset_x + x2 * scale,
                offset_y + y2 * scale,
            )

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_canvas_click(event):
            boxes = getattr(canvas, "_home_hitboxes", {})
            if "login" in boxes and _inside(boxes["login"], event.x, event.y):
                self._build_login_page()
            elif _inside(boxes.get("register", (0, 0, 0, 0)), event.x, event.y):
                self._build_register_page()
            elif _inside(boxes.get("admin", (0, 0, 0, 0)), event.x, event.y):
                self._build_admin_login_page()

        canvas.bind("<Button-1>", _on_canvas_click)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")

            if Image is not None and ImageTk is not None and start_page_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps

                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    source = Image.open(start_page_path).convert("RGB")

                    bg_canvas = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_canvas = bg_canvas.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_canvas.size, "#030302")
                    bg_canvas = Image.blend(bg_canvas, bg_overlay, 0.62)

                    page_image = source.copy()
                    page_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    offset = ((max(w, 1) - page_image.width) // 2, (max(h, 1) - page_image.height) // 2)
                    bg_canvas.paste(page_image, offset)

                    self._home_start_photo = ImageTk.PhotoImage(bg_canvas)
                    canvas.create_image(0, 0, image=self._home_start_photo, anchor="nw")
                except Exception:
                    self._home_start_photo = None
                    canvas.create_text(w / 2, h / 2, text="Glow vth Flow", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")
            else:
                canvas.create_text(w / 2, h / 2, text="Glow vth Flow", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")

            canvas._home_hitboxes = {
                "login": _ref_rect(w, h, (300, 1080, 720, 1180)),
                "register": _ref_rect(w, h, (300, 1220, 720, 1320)),
                "admin": _ref_rect(w, h, (300, 1360, 720, 1460)),
            }
            
            # Draw Admin Access Button
            ax1, ay1, ax2, ay2 = canvas._home_hitboxes["admin"]
            scale = min(w/1024, h/1536)
            self._draw_round_rect(canvas, ax1, ay1, ax2, ay2, radius=int(10 * scale), fill="#1a1710", outline="#9f7a26", width=1)
            canvas.create_text((ax1 + ax2)/2, (ay1 + ay2)/2, text="Admin Access Portal", font=("Georgia", int(20 * scale), "bold"), fill="#f1c34e", anchor="center")
            canvas.configure(cursor="hand2")

        canvas.bind("<Configure>", _on_resize)

    def _build_admin_login_page(self):
        self._clear_window()
        w, h = self.winfo_width(), self.winfo_height()
        if w < 100: w, h = 1120, 896
        
        canvas = tk.Canvas(self, bg="#050505", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        
        bg_path = UI_ASSET_DIR / "login_background.png"
        if bg_path.exists():
            bg_photo = self._load_photo(bg_path, (w, h), crop=True)
            if bg_photo:
                canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                canvas.bg_photo = bg_photo

        frame_w, frame_h = 500, 480
        frame = tk.Frame(self, bg="#0c0c0c", padx=40, pady=40)
        canvas.create_window(w/2, h/2, window=frame, width=frame_w, height=frame_h, anchor="center")
        
        tk.Label(frame, text="Glow Vth Flow", bg="#0c0c0c", fg="#f1c34e", font=("Georgia", 16, "bold")).pack(pady=(0, 10))
        tk.Label(frame, text="Admin Portal", bg="#0c0c0c", fg="#ffffff", font=("Georgia", 28, "bold")).pack(pady=(0, 30))
        
        tk.Label(frame, text="Username", bg="#0c0c0c", fg="#8e867c", font=("Segoe UI", 12)).pack(anchor="w")
        user_entry = tk.Entry(frame, bg="#111111", fg="#ffffff", insertbackground="#f1c34e", relief="solid", bd=1, font=("Segoe UI", 14))
        user_entry.pack(fill="x", pady=(5, 20), ipady=8)
        
        tk.Label(frame, text="Password", bg="#0c0c0c", fg="#8e867c", font=("Segoe UI", 12)).pack(anchor="w")
        pass_entry = tk.Entry(frame, show="*", bg="#111111", fg="#ffffff", insertbackground="#f1c34e", relief="solid", bd=1, font=("Segoe UI", 14))
        pass_entry.pack(fill="x", pady=(5, 30), ipady=8)
        
        def attempt_login():
            if user_entry.get() == "govindaya" and pass_entry.get() == "govindaya":
                self._build_admin_page()
            else:
                messagebox.showerror("Access Denied", "Invalid administrator credentials.")
        
        tk.Button(frame, text="Login to Admin Panel", command=attempt_login, bg="#d9a63a", fg="#111111", font=("Segoe UI", 12, "bold"), pady=10, cursor="hand2", relief="flat").pack(fill="x", pady=(0, 10))
        tk.Button(frame, text="Cancel", command=self._build_home_page, bg="#0c0c0c", fg="#8e867c", font=("Segoe UI", 11), pady=5, cursor="hand2", relief="flat").pack(fill="x")

    def _build_admin_page(self, active_tab="users"):
        self._clear_window()
        
        # Admin Sidebar + Main Area layout
        canvas = tk.Canvas(self, bg="#050505", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            
            # Sidebar
            sidebar_w = 315
            canvas.create_rectangle(0, 0, sidebar_w, h, fill="#0c0c0c", outline="")
            
            # Logo/Branding
            canvas.create_text(sidebar_w/2, 60, text="Glow Vth Flow", font=("Georgia", 28, "bold"), fill="#f1c34e", anchor="center")
            canvas.create_text(sidebar_w/2, 100, text="ADMIN PANEL", font=("Segoe UI", 12, "bold"), fill="#8e867c", anchor="center")

            admin_tabs = [
                ("users", "User Management"),
                ("remedies_skin", "Skin Remedies"),
                ("remedies_hair", "Hair Remedies"),
                ("ai_training", "AI Training Hub"),
                ("back", "<- Back to App"),
            ]
            
            tab_y = 180
            hitboxes = {}
            for key, label in admin_tabs:
                is_active = (key == active_tab)
                bg_color = "#1a1714" if is_active else ""
                text_color = "#f1c34e" if is_active else "#d8d0c6"
                
                if bg_color:
                    canvas.create_rectangle(20, tab_y - 20, sidebar_w - 20, tab_y + 30, fill=bg_color, outline="#3d3329", width=1)
                
                canvas.create_text(50, tab_y + 5, text=label, font=("Segoe UI", 14, "bold" if is_active else "normal"), fill=text_color, anchor="w")
                hitboxes[key] = (0, tab_y - 20, sidebar_w, tab_y + 30)
                tab_y += 70

            canvas._admin_hitboxes = hitboxes
            
            # Main Content Area
            content_x = sidebar_w + 50
            if active_tab == "users":
                self._render_admin_users(canvas, content_x, 60, w - content_x - 50)
            elif active_tab == "remedies_skin":
                self._render_admin_remedies(canvas, "skin", content_x, 60, w - content_x - 50)
            elif active_tab == "remedies_hair":
                self._render_admin_remedies(canvas, "hair", content_x, 60, w - content_x - 50)
            elif active_tab == "ai_training":
                self._render_admin_ai(canvas, content_x, 60)

        def _handle_click(event):
            hitboxes = getattr(canvas, "_admin_hitboxes", {})
            for key, rect in hitboxes.items():
                if rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                    if key == "back": self._build_home_page()
                    else: self._build_admin_page(active_tab=key)
                    return

        canvas.bind("<Configure>", _on_resize)
        canvas.bind("<Button-1>", _handle_click)

    def _render_admin_users(self, canvas, x, y, width):
        canvas.create_text(x, y, text="User Management", font=("Georgia", 32, "bold"), fill="#ffffff", anchor="nw")
        canvas.create_text(x, y + 55, text="Monitor registered accounts and user activity.", font=("Segoe UI", 14), fill="#d8d0c6", anchor="nw")
        
        users = self._load_users()
        row_y = y + 120
        
        # Headers
        canvas.create_text(x, row_y, text="Full Name", font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
        canvas.create_text(x + 200, row_y, text="Username", font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
        canvas.create_text(x + 350, row_y, text="Email", font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
        canvas.create_text(x + 550, row_y, text="Joined", font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
        
        row_y += 40
        canvas.create_line(x, row_y, x + width, row_y, fill="#3d3329")
        row_y += 20
        
        for username, data in list(users.items())[:15]: # Show first 15 for now
            canvas.create_text(x, row_y, text=data.get("full_name", "N/A"), font=("Segoe UI", 11), fill="#ffffff", anchor="nw")
            canvas.create_text(x + 200, row_y, text=username, font=("Segoe UI", 11), fill="#d8d0c6", anchor="nw")
            canvas.create_text(x + 350, row_y, text=data.get("email", "N/A"), font=("Segoe UI", 11), fill="#d8d0c6", anchor="nw")
            canvas.create_text(x + 550, row_y, text=data.get("created_at", "N/A")[:10], font=("Segoe UI", 11), fill="#d8d0c6", anchor="nw")
            row_y += 35

    def _render_admin_remedies(self, canvas, kind, x, y, width):
        title = f"{kind.capitalize()} Remedy Management"
        canvas.create_text(x, y, text=title, font=("Georgia", 32, "bold"), fill="#ffffff", anchor="nw")
        
        from backend.recommendation_models import HAIR_DATASET_PATH, SKIN_DATASET_PATH
        path = HAIR_DATASET_PATH if kind == "hair" else SKIN_DATASET_PATH
        
        import csv
        remedies = []
        if path.exists():
            with open(path, mode='r', encoding='utf-8') as f:
                remedies = list(csv.DictReader(f))
        
        row_y = y + 120
        canvas.create_text(x, row_y, text=f"Total Remedies in Dataset: {len(remedies)}", font=("Segoe UI", 14, "bold"), fill="#f1c34e", anchor="nw")
        
        # Display some remedies
        row_y += 50
        headers = ["Code", "Main Concern", "Recommended Remedy"]
        offsets = [0, 80, 250]
        for h, off in zip(headers, offsets):
            canvas.create_text(x + off, row_y, text=h, font=("Segoe UI", 11, "bold"), fill="#8e867c", anchor="nw")
        
        row_y += 30
        for r in remedies[:10]:
            canvas.create_text(x, row_y, text=r.get("remedy_code", ""), font=("Segoe UI", 10), fill="#ffffff", anchor="nw")
            canvas.create_text(x + 80, row_y, text=r.get("main_concern", "")[:25], font=("Segoe UI", 10), fill="#d8d0c6", anchor="nw")
            canvas.create_text(x + 250, row_y, text=r.get("recommended_remedy", r.get("remedy", ""))[:60], font=("Segoe UI", 10), fill="#d8d0c6", anchor="nw")
            row_y += 25
            
        # Add Remedy Button (UI Placeholder)
        btn_y = row_y + 40
        btn = tk.Button(self, text=f"+ Add New {kind.capitalize()} Remedy", bg="#d9a63a", fg="#111111", font=("Segoe UI", 11, "bold"), padx=20, pady=8, relief="flat")
        canvas.create_window(x, btn_y, window=btn, anchor="nw")

    def _render_admin_ai(self, canvas, x, y):
        canvas.create_text(x, y, text="AI Training Hub", font=("Georgia", 32, "bold"), fill="#ffffff", anchor="nw")
        canvas.create_text(x, y + 55, text="Synchronize datasets and retrain the recommendation engine.", font=("Segoe UI", 14), fill="#d8d0c6", anchor="nw")
        
        info_y = y + 150
        info_text = (
            "Training the model will re-read all CSV datasets and rebuild the\n"
            "Random Forest classifiers for both Skin and Hair recommendations.\n\n"
            "Status: Engine Ready\n"
            "Last Sync: Just now"
        )
        canvas.create_text(x, info_y, text=info_text, font=("Segoe UI", 13), fill="#ffffff", anchor="nw")
        
        def start_training():
            try:
                from backend.recommendation_models import load_models
                self.hair_model, self.skin_model = load_models()
                messagebox.showinfo("AI Training", "Recommendation models have been successfully retrained and updated!")
            except Exception as e:
                messagebox.showerror("Training Error", f"Failed to retrain models: {e}")

        train_btn = tk.Button(self, text="Retrain AI Models Now", command=start_training, bg="#f1c34e", fg="#111111", font=("Georgia", 14, "bold"), padx=40, pady=15, relief="flat", cursor="hand2")
        canvas.create_window(x, info_y + 180, window=train_btn, anchor="nw")

    def _load_icon(self, name, size=(30, 30)):
        if not hasattr(self, '_icon_cache'):
            self._icon_cache = {}
        cache_key = f"{name}_{size[0]}x{size[1]}"
        if cache_key in self._icon_cache:
            return self._icon_cache[cache_key]
        
        icon_path = UI_ASSET_DIR / "icons" / f"{name}.png"
        if not icon_path.exists():
            return None
            
        try:
            from PIL import Image, ImageTk
            img = Image.open(icon_path).convert("RGBA")
            img = img.resize(size, Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            self._icon_cache[cache_key] = photo
            self._image_refs.append(photo)
            return photo
        except Exception:
            return None

    def _build_login_page(self):
        self._clear_window()
        self.current_user = None

        canvas = tk.Canvas(self, highlightthickness=0, bg="#0d0d0d")
        canvas.pack(fill="both", expand=True)

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()

        placeholder_fg = "#b9b2aa"
        entry_fg = "#f5f0e8"
        entry_bg = "#111111"
        username_placeholder = "Username or Email"
        password_placeholder = "Password"
        self._login_username_placeholder = True
        self._login_password_placeholder = True

        u_entry = tk.Entry(
            self,
            textvariable=self.username_var,
            font=("Georgia", 16),
            bg=entry_bg,
            fg=placeholder_fg,
            insertbackground="#f4bd4f",
            bd=0,
            highlightthickness=0,
            relief="flat",
        )
        p_entry = tk.Entry(
            self,
            textvariable=self.password_var,
            font=("Georgia", 16),
            bg=entry_bg,
            fg=placeholder_fg,
            insertbackground="#f4bd4f",
            bd=0,
            highlightthickness=0,
            relief="flat",
        )
        self.username_var.set(username_placeholder)
        self.password_var.set(password_placeholder)
        
        self.show_login_pw = False
        def _toggle_login_pw():
            if self._login_password_placeholder: return
            self.show_login_pw = not self.show_login_pw
            p_entry.configure(show="" if self.show_login_pw else "*")

        def _focus_user(e=None):
            if self._login_username_placeholder:
                self.username_var.set("")
                u_entry.configure(fg=entry_fg)
                self._login_username_placeholder = False

        def _blur_user(e=None):
            if not self.username_var.get():
                self.username_var.set(username_placeholder)
                u_entry.configure(fg=placeholder_fg)
                self._login_username_placeholder = True

        def _focus_password(e=None):
            if self._login_password_placeholder:
                self.password_var.set("")
                p_entry.configure(show="*", fg=entry_fg)
                self._login_password_placeholder = False

        def _blur_password(e=None):
            if not self.password_var.get():
                p_entry.configure(show="", fg=placeholder_fg)
                self.password_var.set(password_placeholder)
                self._login_password_placeholder = True

        def _on_login(e=None):
            username = "" if self._login_username_placeholder else self.username_var.get()
            password = "" if self._login_password_placeholder else self.password_var.get()
            self._login_user(username, password)

        def _on_register(e=None):
            self._build_register_page()

        u_entry.bind("<FocusIn>", _focus_user)
        u_entry.bind("<FocusOut>", _blur_user)
        p_entry.bind("<FocusIn>", _focus_password)
        p_entry.bind("<FocusOut>", _blur_password)
        u_entry.bind("<Return>", lambda e: p_entry.focus_set())
        p_entry.bind("<Return>", _on_login)

        reference_path = UI_ASSET_DIR / "login_reference.png"
        reference_size = (1402, 1122)
        canvas._login_hitboxes = {}

        def _ref_rect(w, h, rect):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            render_w = src_w * scale
            render_h = src_h * scale
            offset_x = (w - render_w) / 2
            offset_y = (h - render_h) / 2
            x1, y1, x2, y2 = rect
            return (
                offset_x + x1 * scale,
                offset_y + y1 * scale,
                offset_x + x2 * scale,
                offset_y + y2 * scale,
            )

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_canvas_click(event):
            boxes = getattr(canvas, "_login_hitboxes", {})
            if "login" in boxes and _inside(boxes["login"], event.x, event.y):
                _on_login()
            elif "signup" in boxes and _inside(boxes["signup"], event.x, event.y):
                _on_register()
            elif "forgot" in boxes and _inside(boxes["forgot"], event.x, event.y):
                self._build_forgot_password_page()
            elif "eye" in boxes and _inside(boxes["eye"], event.x, event.y):
                _toggle_login_pw()
            elif "continue_leaf" in boxes and _inside(boxes["continue_leaf"], event.x, event.y):
                messagebox.showinfo("Social Login", "Social login integration is coming soon!")

        def _on_motion(event):
            boxes = getattr(canvas, "_login_hitboxes", {})
            for rect in boxes.values():
                if _inside(rect, event.x, event.y):
                    canvas.configure(cursor="hand2")
                    return
            canvas.configure(cursor="")

        canvas.bind("<Motion>", _on_motion)
        canvas.bind("<Button-1>", _on_canvas_click)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps
                    source = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS

                    bg_image = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_image = bg_image.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_image.size, "#030302")
                    bg_image = Image.blend(bg_image, bg_overlay, 0.62)

                    page_image = source.copy()
                    
                    # Mask out Remember Me option directly on image
                    from PIL import ImageDraw
                    draw = ImageDraw.Draw(page_image)
                    draw.rectangle([700, 580, 930, 620], fill="#0c0c0c")
                    
                    page_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    offset = ((max(w, 1) - page_image.width) // 2, (max(h, 1) - page_image.height) // 2)
                    bg_image.paste(page_image, offset)

                    bg_photo = ImageTk.PhotoImage(bg_image)
                    canvas.bg_photo = bg_photo
                    canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                except Exception:
                    canvas.configure(bg="#0d0d0d")
            else:
                canvas.configure(bg="#0d0d0d")

            user_box = _ref_rect(w, h, (826, 393, 1185, 426))
            pass_box = _ref_rect(w, h, (826, 503, 1125, 537))
            login_box = _ref_rect(w, h, (753, 647, 1208, 718))
            signup_box = _ref_rect(w, h, (1048, 883, 1135, 924))
            forgot_box = _ref_rect(w, h, (1050, 582, 1212, 623))

            canvas._login_hitboxes = {
                "login": login_box,
                "signup": signup_box,
                "forgot": forgot_box,
                "eye": _ref_rect(w, h, (1125, 503, 1185, 537)),
                "continue_leaf": _ref_rect(w, h, (952, 787, 1009, 839)),
            }
            
            # Mask out "Remember Me" option
            remember_me_mask = _ref_rect(w, h, (745, 580, 930, 620))
            canvas.create_rectangle(
                *remember_me_mask,
                fill="#0c0c0c",
                outline="#0c0c0c"
            )

            user_h = max(24, int(user_box[3] - user_box[1]))
            pass_h = max(24, int(pass_box[3] - pass_box[1]))
            font_size = max(10, min(18, int(user_h * 0.55)))
            u_entry.configure(font=("Georgia", font_size), bg="#181a19")
            p_entry.configure(font=("Georgia", font_size), bg="#181a19")
            canvas.create_window(
                user_box[0],
                (user_box[1] + user_box[3]) / 2,
                window=u_entry,
                width=max(120, user_box[2] - user_box[0]),
                height=user_h,
                anchor="w",
            )
            canvas.create_window(
                pass_box[0],
                (pass_box[1] + pass_box[3]) / 2,
                window=p_entry,
                width=max(120, pass_box[2] - pass_box[0]),
                height=pass_h,
                anchor="w",
            )

        canvas.bind("<Configure>", _on_resize)

    def _build_register_page(self):
        self._clear_window()
        self.current_user = None

        canvas = tk.Canvas(self, highlightthickness=0, bg="#0d0d0d")
        canvas.pack(fill="both", expand=True)

        self.reg_fname_var = tk.StringVar()
        self.reg_uname_var = tk.StringVar()
        self.reg_email_var = tk.StringVar()
        self.reg_phone_var = tk.StringVar()
        self.reg_pass_var = tk.StringVar()
        self.reg_conf_var = tk.StringVar()
        self.reg_dob_var = tk.StringVar()
        self.reg_gender_var = tk.StringVar()
        
        self.show_pw1 = False
        self.show_pw2 = False
        
        def _toggle_pw1():
            if field_state["password"]: return
            self.show_pw1 = not self.show_pw1
            pw_entry.configure(show="" if self.show_pw1 else "*")

        def _toggle_pw2():
            if field_state["confirm"]: return
            self.show_pw2 = not self.show_pw2
            cp_entry.configure(show="" if self.show_pw2 else "*")

        placeholder_fg = "#c8c0b8"
        entry_fg = "#f5f0e8"
        entry_bg = "#111111"
        field_state = {
            "full_name": True,
            "username": True,
            "email": True,
            "phone": True,
            "password": True,
            "confirm": True,
            "date_of_birth": True,
        }

        def _make_entry(var, placeholder, key, show_password=False):
            entry = tk.Entry(
                self,
                textvariable=var,
                font=("Georgia", 14),
                bg=entry_bg,
                fg=placeholder_fg,
                insertbackground="#f4bd4f",
                bd=0,
                highlightthickness=0,
                relief="flat",
            )
            var.set(placeholder)

            def _focus(e=None):
                if field_state[key]:
                    var.set("")
                    entry.configure(fg=entry_fg)
                    if show_password:
                        entry.configure(show="*")
                    field_state[key] = False

            def _blur(e=None):
                if not var.get():
                    entry.configure(fg=placeholder_fg, show="")
                    var.set(placeholder)
                    field_state[key] = True

            entry.bind("<FocusIn>", _focus)
            entry.bind("<FocusOut>", _blur)
            return entry

        fn_entry = _make_entry(self.reg_fname_var, "Full Name", "full_name")
        un_entry = _make_entry(self.reg_uname_var, "Username", "username")
        email_entry = _make_entry(self.reg_email_var, "Email Address", "email")
        phone_entry = _make_entry(self.reg_phone_var, "Phone Number", "phone")
        pw_entry = _make_entry(self.reg_pass_var, "Password", "password", show_password=True)
        cp_entry = _make_entry(self.reg_conf_var, "Confirm Password", "confirm", show_password=True)
        dob_entry = _make_entry(self.reg_dob_var, "Date of Birth", "date_of_birth")

        gender_options = []
        for gender in ("Male", "Female", "Other"):
            option = tk.Radiobutton(
                self,
                text=gender,
                variable=self.reg_gender_var,
                value=gender.lower(),
                bg="#141312",
                fg="#d8d0c6",
                activebackground="#141312",
                activeforeground="#f1c34e",
                selectcolor="#141312",
                cursor="hand2",
                font=("Georgia", 12),
                bd=0,
                highlightthickness=0,
            )
            gender_options.append(option)

        def _value(var, key):
            return "" if field_state[key] else var.get()

        def _on_register(e=None):
            self._register_user(
                _value(self.reg_fname_var, "full_name"),
                _value(self.reg_uname_var, "username"),
                _value(self.reg_pass_var, "password"),
                _value(self.reg_conf_var, "confirm"),
                _value(self.reg_email_var, "email"),
                _value(self.reg_phone_var, "phone"),
                _value(self.reg_dob_var, "date_of_birth"),
                self.reg_gender_var.get(),
            )

        def _on_login(e=None):
            self._build_login_page()

        fn_entry.bind("<Return>", lambda e: un_entry.focus_set())
        un_entry.bind("<Return>", lambda e: email_entry.focus_set())
        email_entry.bind("<Return>", lambda e: phone_entry.focus_set())
        phone_entry.bind("<Return>", lambda e: pw_entry.focus_set())
        pw_entry.bind("<Return>", lambda e: cp_entry.focus_set())
        cp_entry.bind("<Return>", lambda e: dob_entry.focus_set())
        dob_entry.bind("<Return>", _on_register)

        reference_path = UI_ASSET_DIR / "register_reference.png"
        reference_size = (1182, 1330)
        canvas._register_hitboxes = {}

        def _ref_rect(w, h, rect):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            render_w = src_w * scale
            render_h = src_h * scale
            offset_x = (w - render_w) / 2
            offset_y = (h - render_h) / 2
            x1, y1, x2, y2 = rect
            return (
                offset_x + x1 * scale,
                offset_y + y1 * scale,
                offset_x + x2 * scale,
                offset_y + y2 * scale,
            )

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_canvas_click(event):
            boxes = getattr(canvas, "_register_hitboxes", {})
            if "register" in boxes and _inside(boxes["register"], event.x, event.y):
                _on_register()
            elif "login" in boxes and _inside(boxes["login"], event.x, event.y):
                _on_login()
            elif "eye1" in boxes and _inside(boxes["eye1"], event.x, event.y):
                _toggle_pw1()
            elif "eye2" in boxes and _inside(boxes["eye2"], event.x, event.y):
                _toggle_pw2()

        def _on_motion(event):
            boxes = getattr(canvas, "_register_hitboxes", {})
            for rect in boxes.values():
                if _inside(rect, event.x, event.y):
                    canvas.configure(cursor="hand2")
                    return
            canvas.configure(cursor="")

        canvas.bind("<Motion>", _on_motion)
        canvas.bind("<Button-1>", _on_canvas_click)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps
                    source = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS

                    bg_image = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_image = bg_image.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_image.size, "#030302")
                    bg_image = Image.blend(bg_image, bg_overlay, 0.62)

                    page_image = source.copy()
                    page_image.thumbnail((max(w, 1), max(h, 1)), resample)

                    offset_x = (w - page_image.width) // 2
                    offset_y = (h - page_image.height) // 2

                    bg_image.paste(page_image, (offset_x, offset_y))

                    bg_photo = ImageTk.PhotoImage(bg_image)
                    canvas.register_bg_photo = bg_photo
                    canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                except Exception:
                    canvas.configure(bg="#0d0d0d")

            full_name_box = _ref_rect(w, h, (648, 352, 833, 382))
            username_box = _ref_rect(w, h, (914, 352, 1104, 382))
            email_box = _ref_rect(w, h, (648, 438, 1098, 468))
            phone_box = _ref_rect(w, h, (648, 524, 1098, 554))
            password_box = _ref_rect(w, h, (648, 613, 1048, 643))
            confirm_box = _ref_rect(w, h, (648, 699, 1048, 729))
            dob_box = _ref_rect(w, h, (648, 780, 1048, 810))
            male_box = _ref_rect(w, h, (760, 852, 835, 888))
            female_box = _ref_rect(w, h, (885, 852, 980, 888))
            other_box = _ref_rect(w, h, (1008, 852, 1094, 888))
            register_box = _ref_rect(w, h, (590, 973, 1101, 1035))
            login_box = _ref_rect(w, h, (929, 1171, 990, 1205))

            canvas._register_hitboxes = {
                "register": register_box,
                "login": login_box,
                "eye1": _ref_rect(w, h, (1048, 613, 1088, 643)),
                "eye2": _ref_rect(w, h, (1048, 699, 1088, 729)),
            }

            row_h = max(24, int(full_name_box[3] - full_name_box[1]))
            wide_h = max(24, int(password_box[3] - password_box[1]))
            font_size = max(9, min(16, int(row_h * 0.55)))
            for entry in (fn_entry, un_entry, email_entry, phone_entry, pw_entry, cp_entry, dob_entry):
                entry.configure(font=("Georgia", font_size), bg=entry_bg)
            for option in gender_options:
                option.configure(font=("Georgia", max(8, min(13, font_size))))

            canvas.create_window(
                full_name_box[0],
                (full_name_box[1] + full_name_box[3]) / 2,
                window=fn_entry,
                width=max(90, full_name_box[2] - full_name_box[0]),
                height=row_h,
                anchor="w",
            )
            canvas.create_window(
                username_box[0],
                (username_box[1] + username_box[3]) / 2,
                window=un_entry,
                width=max(90, username_box[2] - username_box[0]),
                height=row_h,
                anchor="w",
            )
            canvas.create_window(
                email_box[0],
                (email_box[1] + email_box[3]) / 2,
                window=email_entry,
                width=max(120, email_box[2] - email_box[0]),
                height=row_h,
                anchor="w",
            )
            canvas.create_window(
                phone_box[0],
                (phone_box[1] + phone_box[3]) / 2,
                window=phone_entry,
                width=max(120, phone_box[2] - phone_box[0]),
                height=row_h,
                anchor="w",
            )
            canvas.create_window(
                password_box[0],
                (password_box[1] + password_box[3]) / 2,
                window=pw_entry,
                width=max(120, password_box[2] - password_box[0]),
                height=wide_h,
                anchor="w",
            )
            canvas.create_window(
                confirm_box[0],
                (confirm_box[1] + confirm_box[3]) / 2,
                window=cp_entry,
                width=max(120, confirm_box[2] - confirm_box[0]),
                height=wide_h,
                anchor="w",
            )
            canvas.create_window(
                dob_box[0],
                (dob_box[1] + dob_box[3]) / 2,
                window=dob_entry,
                width=max(120, dob_box[2] - dob_box[0]),
                height=row_h,
                anchor="w",
            )
            for option, option_box in zip(gender_options, (male_box, female_box, other_box)):
                canvas.create_window(
                    option_box[0],
                    (option_box[1] + option_box[3]) / 2,
                    window=option,
                    width=max(70, option_box[2] - option_box[0]),
                    height=max(24, option_box[3] - option_box[1]),
                    anchor="w",
                )

        canvas.bind("<Configure>", _on_resize)

    def _register_user(self, full_name, username, password, confirm_password, email="", phone="", date_of_birth="", gender=""):
        full_name = str(full_name or "").strip()
        username_key = self._normalize_username(username)
        email = str(email or "").strip()
        phone = str(phone or "").strip()
        date_of_birth = str(date_of_birth or "").strip()
        gender = str(gender or "").strip()

        missing_fields = []
        if not full_name:
            missing_fields.append("Full Name")
        if not username_key:
            missing_fields.append("Username")
        if not email:
            missing_fields.append("Email Address")
        if not phone:
            missing_fields.append("Phone Number")
        if not password:
            missing_fields.append("Password")
        if not confirm_password:
            missing_fields.append("Confirm Password")

        if missing_fields:
            messagebox.showwarning(
                "Missing details",
                f"Please enter {self._format_missing_fields(missing_fields)}.",
            )
            return

        # Email validation
        import re
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, email):
            messagebox.showwarning("Invalid Email", "Please enter a valid email address.")
            return

        # Phone validation
        if not phone.isdigit() or len(phone) != 10:
            messagebox.showwarning("Invalid Phone", "Phone number must be exactly 10 digits.")
            return

        if password != confirm_password:
            messagebox.showwarning("Password mismatch", "Password and confirm password do not match.")
            return

        if len(password) < 4:
            messagebox.showwarning("Weak password", "Password must be at least 4 characters.")
            return

        users = self._load_users()
        if username_key in users:
            messagebox.showwarning("Account exists", "This username is already registered.")
            return

        import secrets
        salt = secrets.token_hex(16)
        users[username_key] = {
            "full_name": full_name,
            "username": username_key,
            "date_of_birth": date_of_birth,
            "gender": gender,
            "phone": phone,
            "email": email,
            "salt": salt,
            "password_hash": self._hash_password(password, salt),
            "analysis_history": [],
        }

        try:
            self._save_users(users)
        except OSError as exc:
            messagebox.showerror("Register failed", f"Could not save account.\n\nDetails: {exc}")
            return

        messagebox.showinfo("Registered", "Account created successfully. Please login.")
        self._build_login_page()


    def _build_forgot_password_page(self):
        self._clear_window()
        self.current_user = None

        canvas = tk.Canvas(self, highlightthickness=0, bg="#0d0d0d")
        canvas.pack(fill="both", expand=True)

        self.forgot_email_var = tk.StringVar()
        self.forgot_phone_var = tk.StringVar()
        self.forgot_pass_var = tk.StringVar()
        self.forgot_conf_var = tk.StringVar()

        placeholder_fg = "#c8c0b8"
        entry_fg = "#f5f0e8"
        entry_bg = "#111111"
        
        field_state = {
            "email": True,
            "phone": True,
            "password": True,
            "confirm": True,
        }

        def _make_entry(var, placeholder, key, show_password=False):
            entry = tk.Entry(
                self,
                textvariable=var,
                font=("Georgia", 14),
                bg=entry_bg,
                fg=placeholder_fg,
                insertbackground="#f4bd4f",
                bd=0,
                highlightthickness=0,
                relief="flat",
            )
            var.set(placeholder)

            def _focus(e=None):
                if field_state[key]:
                    var.set("")
                    entry.configure(fg=entry_fg)
                    if show_password:
                        entry.configure(show="*")
                    field_state[key] = False

            def _blur(e=None):
                if not var.get():
                    entry.configure(fg=placeholder_fg, show="")
                    var.set(placeholder)
                    field_state[key] = True

            entry.bind("<FocusIn>", _focus)
            entry.bind("<FocusOut>", _blur)
            return entry

        email_entry = _make_entry(self.forgot_email_var, "Registered Email", "email")
        phone_entry = _make_entry(self.forgot_phone_var, "Phone Number", "phone")
        pw_entry = _make_entry(self.forgot_pass_var, "New Password", "password", show_password=True)
        cp_entry = _make_entry(self.forgot_conf_var, "Confirm New Password", "confirm", show_password=True)

        def _on_reset(e=None):
            self._reset_password(
                "" if field_state["email"] else self.forgot_email_var.get(),
                "" if field_state["phone"] else self.forgot_phone_var.get(),
                "" if field_state["password"] else self.forgot_pass_var.get(),
                "" if field_state["confirm"] else self.forgot_conf_var.get(),
            )

        def _on_back(e=None):
            self._build_login_page()

        reference_path = UI_ASSET_DIR / "login_reference.png"
        reference_size = (1402, 1122)
        
        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            
            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps
                    source = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    bg_image = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_image = bg_image.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_image.size, "#030302")
                    bg_image = Image.blend(bg_image, bg_overlay, 0.7)
                    bg_photo = ImageTk.PhotoImage(bg_image)
                    canvas.forgot_bg_photo = bg_photo
                    canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                except Exception:
                    canvas.configure(bg="#0d0d0d")
            
            canvas.create_text(w/2, h/2 - 220, text="Reset Password", font=("Georgia", 32, "bold"), fill="#f1c34e")
            
            box_w = 400
            box_h = 40
            spacing = 60
            start_y = h/2 - 120
            
            for i, entry in enumerate([email_entry, phone_entry, pw_entry, cp_entry]):
                canvas.create_window(w/2, start_y + i*spacing, window=entry, width=box_w, height=box_h)
            
            reset_btn = tk.Button(self, text="RESET PASSWORD", command=_on_reset, bg="#d9a63a", fg="#111111", 
                                 font=("Georgia", 14, "bold"), padx=40, pady=10, relief="flat", cursor="hand2")
            canvas.create_window(w/2, start_y + 4*spacing + 20, window=reset_btn)
            
            back_btn = tk.Button(self, text="Back to Login", command=_on_back, bg="#111111", fg="#d9a63a", 
                                font=("Georgia", 12), padx=20, pady=5, relief="flat", cursor="hand2", bd=1, highlightbackground="#d9a63a")
            canvas.create_window(w/2, start_y + 5*spacing + 40, window=back_btn)

        canvas.bind("<Configure>", _on_resize)

    def _reset_password(self, email, phone, password, confirm_password):
        email = str(email or "").strip()
        phone = str(phone or "").strip()
        
        if not email or not phone or not password or not confirm_password:
            from tkinter import messagebox
            messagebox.showwarning("Missing details", "Please fill in all fields.")
            return

        import re
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, email):
            from tkinter import messagebox
            messagebox.showwarning("Invalid Email", "Please enter a valid email address.")
            return

        if not phone.isdigit() or len(phone) != 10:
            from tkinter import messagebox
            messagebox.showwarning("Invalid Phone", "Phone number must be exactly 10 digits.")
            return

        if password != confirm_password:
            from tkinter import messagebox
            messagebox.showwarning("Password mismatch", "Passwords do not match.")
            return

        if len(password) < 4:
            from tkinter import messagebox
            messagebox.showwarning("Weak password", "Password must be at least 4 characters.")
            return

        users = self._load_users()
        found_user = None
        for username, data in users.items():
            if data.get("email") == email and data.get("phone") == phone:
                found_user = username
                break
        
        if not found_user:
            from tkinter import messagebox
            messagebox.showerror("Error", "No account found with these details.")
            return

        import secrets
        salt = secrets.token_hex(16)
        users[found_user]["salt"] = salt
        users[found_user]["password_hash"] = self._hash_password(password, salt)
        
        try:
            self._save_users(users)
            from tkinter import messagebox
            messagebox.showinfo("Success", "Password reset successfully! Please login with your new password.")
            self._build_login_page()
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Error", f"Failed to reset password: {e}")

    def _login_user(self, username, password):
        username_key = self._normalize_username(username)

        missing_fields = []
        if not username_key:
            missing_fields.append("Username or Email")
        if not password:
            missing_fields.append("Password")

        if missing_fields:
            messagebox.showwarning(
                "Missing details",
                f"Please enter {self._format_missing_fields(missing_fields)}.",
            )
            return

        users = self._load_users()
        user = users.get(username_key)

        # Support login via email or phone number
        if not user:
            for u in users.values():
                if u.get("email") == username or u.get("phone") == username:
                    user = u
                    break

        if not user:
            messagebox.showerror("Login failed", "Invalid username or password.")
            return

        expected_hash = user.get("password_hash", "")
        salt = user.get("salt", "")
        if not secrets.compare_digest(expected_hash, self._hash_password(password, salt)):
            messagebox.showerror("Login failed", "Invalid username or password.")
            return

        self.current_user = {
            "username": username_key,
            "full_name": user.get("full_name", ""),
        }
        self._build_dashboard_page()

    def _build_page_header(self, subtitle, show_back=False):
        header = ttk.Frame(self, padding=(30, 22, 30, 8))
        header.pack(fill="x")

        title_row = ttk.Frame(header)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="Skin and Hair Care Advisor", style="Title.TLabel").pack(side="left", anchor="w")
        ttk.Button(title_row, text="Logout", style="Ghost.TButton", command=self._confirm_logout).pack(side="right")

        if show_back:
            ttk.Button(title_row, text="Back", style="Ghost.TButton", command=self._build_dashboard_page).pack(side="right", padx=(0, 10))

        ttk.Label(header, text=subtitle, style="Subtitle.TLabel").pack(anchor="w", pady=(4, 0))

    def _get_display_name(self):
        if not self.current_user:
            return "User"
        return self.current_user.get("full_name") or self.current_user.get("username") or "User"

    def _confirm_logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            self._build_login_page()

    def _get_user_age_group(self):
        username = self._current_username()
        if not username:
            return None
        
        users = self._load_users()
        user = users.get(username, {})
        dob = user.get("date_of_birth")
        if not dob:
            return None
            
        try:
            birth_year = None
            if "/" in dob:
                parts = dob.split("/")
                if len(parts) == 3:
                    birth_year = int(parts[2])
            elif len(dob) == 8 and dob.isdigit():
                birth_year = int(dob[4:])
            
            if birth_year:
                current_year = datetime.now().year
                age = current_year - birth_year
                
                if age < 18: return "Below 18"
                if 18 <= age <= 25: return "18-25"
                if 26 <= age <= 35: return "26-35"
                if 36 <= age <= 50: return "36-50"
                return "Above 50"
        except (ValueError, IndexError):
            pass
        return None

    def _get_user_age_value(self):
        username = self._current_username()
        if not username:
            return None
        
        users = self._load_users()
        user = users.get(username, {})
        dob = user.get("date_of_birth")
        if not dob:
            return None
            
        try:
            birth_year = None
            if "/" in dob:
                parts = dob.split("/")
                if len(parts) == 3:
                    birth_year = int(parts[2])
            elif len(dob) == 8 and dob.isdigit():
                birth_year = int(dob[4:])
            
            if birth_year:
                current_year = datetime.now().year
                return current_year - birth_year
        except (ValueError, IndexError):
            pass
        return None

    def _dashboard_stats(self):
        history = self._analysis_history()
        now = datetime.now()
        monthly_count = 0
        analysis_count = len(history)
        scores = []
        for item in history:
            try:
                item_date = datetime.fromisoformat(item.get("timestamp", ""))
            except ValueError:
                item_date = None
            if item_date and item_date.year == now.year and item_date.month == now.month:
                monthly_count += 1
            score = item.get("score")
            if isinstance(score, (int, float)):
                scores.append(score)

        if scores:
            overall = int(round(sum(scores) / len(scores)))
        else:
            overall = 0

        if overall >= 85:
            label = "Excellent"
            note = "Glowing progress!"
        elif overall >= 70:
            label = "Good"
            note = "Keep it up!"
        elif overall >= 55:
            label = "Fair"
            note = "Stay consistent!"
        else:
            label = "New"
            note = "Start your journey!"

        return {
            "history": history,
            "overall": overall,
            "label": label,
            "note": note,
            "analysis_count": analysis_count,
            "monthly_count": monthly_count,
        }

    def _build_dashboard_page(self):
        self._clear_window()

        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        reference_path = UI_ASSET_DIR / "dashboard_reference.png"
        reference_size = (1536, 1024)
        canvas._dashboard_hitboxes = {}

        def _ref_rect(w, h, rect):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            render_w = src_w * scale
            render_h = src_h * scale
            offset_x = (w - render_w) / 2
            offset_y = (h - render_h) / 2
            x1, y1, x2, y2 = rect
            return (
                offset_x + x1 * scale,
                offset_y + y1 * scale,
                offset_x + x2 * scale,
                offset_y + y2 * scale,
            )

        def _ref_point(w, h, x, y):
            x1, y1, _, _ = _ref_rect(w, h, (x, y, x, y))
            return x1, y1

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_click(event):
            boxes = getattr(canvas, "_dashboard_hitboxes", {})
            for key, rect in boxes.items():
                if _inside(rect, event.x, event.y):
                    if key == "dashboard": self._build_dashboard_page()
                    elif key == "sidebar_skin": self._open_skin_form()
                    elif key == "sidebar_hair": self._open_hair_form()
                    elif key == "history": self._show_history_reports()
                    elif key == "profile": self._show_profile_page()
                    elif key == "logout": self._confirm_logout()
                    elif key == "skin": self._open_skin_form()
                    elif key == "hair": self._open_hair_form()

        canvas.bind("<Button-1>", _on_click)

        def _on_motion(event):
            boxes = getattr(canvas, "_dashboard_hitboxes", {})
            for rect in boxes.values():
                if _inside(rect, event.x, event.y):
                    canvas.configure(cursor="hand2")
                    return
            canvas.configure(cursor="")
            
        canvas.bind("<Motion>", _on_motion)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            stats = self._dashboard_stats()
            display_name = self._get_display_name().split()[0]

            # Draw Sidebar
            sidebar_hitboxes = self._draw_sidebar(canvas, w, h, active_tab="dashboard")
            canvas._dashboard_hitboxes = sidebar_hitboxes
            sidebar_w = sidebar_hitboxes["dashboard"][2]
            content_scale = min(max(w - sidebar_w, 1) / 1221, max(h, 1) / 1024)
            content_x = sidebar_w
            content_y = 0

            def _content_point(x, y):
                return content_x + (x - 315) * content_scale, content_y + y * content_scale

            def _content_rect(rect):
                x1, y1 = _content_point(rect[0], rect[1])
                x2, y2 = _content_point(rect[2], rect[3])
                return x1, y1, x2, y2

            def _content_font(family, size, *extra):
                return (family, max(8, int(size * content_scale)), *extra)

            def _content_text(x, y, text, font, fill="#ffffff", anchor="nw", **kwargs):
                canvas.create_text(
                    *_content_point(x, y),
                    text=text,
                    font=_content_font(*font),
                    fill=fill,
                    anchor=anchor,
                    **kwargs,
                )

            def _content_mask(rect, fill="#070808"):
                canvas.create_rectangle(*_content_rect(rect), fill=fill, outline=fill)

            def _draw_live_dashboard_values():
                history = stats["history"]
                today_label = datetime.now().strftime("%b %d, %Y")

                # Cover the static sample-user data baked into dashboard_reference.png.
                for rect, fill in [
                    ((315, 0, 1536, 110), "#050505"),       # Top header bar (Search, Bell, etc.)
                    ((345, 118, 900, 195), "#050505"),      # welcome Surya text
                    ((1215, 18, 1485, 92), "#050505"),      # top-right user icon/text
                    ((1248, 120, 1448, 185), "#070707"),    # sample date
                    ((435, 235, 560, 355), "#0c0a0d"),      # sample score ring/value
                    ((590, 245, 785, 355), "#0c0a0d"),      # score label/value/note
                    ((1125, 272, 1290, 360), "#090908"),    # analyses count/note
                ]:
                    _content_mask(rect, fill)

                _content_text(
                    350,
                    35,
                    f"Welcome back, {display_name}!",
                    ("Georgia", 34, "bold"),
                    fill="#f1c34e",
                )
                _content_text(
                    350,
                    80,
                    "Here's your skin & hair health overview",
                    ("Segoe UI", 18),
                    fill="#f5f0e8",
                )
                _content_text(
                    1318,
                    35,
                    f"Hello, {display_name}!",
                    ("Georgia", 21, "bold"),
                    fill="#fff2c6",
                )
                _content_text(1320, 145, today_label, ("Segoe UI", 18), fill="#f5f0e8")

                sx1, sy1, sx2, sy2 = _content_rect((435, 235, 560, 355))
                canvas.create_oval(sx1, sy1, sx2, sy2, fill="#100d10", outline="#5d2130", width=max(2, int(5 * content_scale)))
                _content_text(
                    498,
                    295,
                    f"{stats['overall']}%",
                    ("Georgia", 29),
                    fill="#ffffff",
                    anchor="center",
                )
                _content_text(592, 248, "Overall Score", ("Segoe UI", 19), fill="#ffffff")
                _content_text(592, 288, stats["label"], ("Georgia", 31, "bold"), fill="#ffffff")
                _content_text(592, 338, stats["note"], ("Segoe UI", 17), fill="#9ee352")

                _content_text(1132, 284, str(stats["analysis_count"]), ("Georgia", 33), fill="#ffffff")
                _content_text(1132, 340, f"This Month: {stats['monthly_count']}", ("Segoe UI", 16), fill="#9ee352")

                panel = _content_rect((878, 680, 1455, 996))
                self._draw_round_rect(
                    canvas,
                    *panel,
                    radius=max(10, int(18 * content_scale)),
                    fill="#070806",
                    outline="#6f551e",
                    width=max(1, int(1.2 * content_scale)),
                )
                _content_text(902, 704, "Recent Analysis", ("Georgia", 20, "bold"), fill="#f6cf72")
                _content_text(1348, 708, "View All  ->", ("Segoe UI", 13, "bold"), fill="#f6cf72")

                for index, item in enumerate(history[:4]):
                    row_y = 742 + index * 58
                    is_skin = item.get("type") == "skin"
                    analysis_type = "Skin Analysis" if is_skin else "Hair Analysis"
                    label = str(item.get("label") or "Completed")
                    date = str(item.get("date") or "")
                    if len(label) > 26:
                        label = label[:23] + "..."

                    ix1, iy1, ix2, iy2 = _content_rect((904, row_y - 4, 950, row_y + 42))
                    canvas.create_oval(ix1, iy1, ix2, iy2, fill="#13110d", outline="#9f7a26", width=max(1, int(1.2 * content_scale)))
                    icon_size = (max(15, int(28 * content_scale)), max(15, int(28 * content_scale)))
                    icon = self._load_icon("shield" if is_skin else "leaf", icon_size)
                    if icon:
                        canvas.create_image((ix1 + ix2) / 2, (iy1 + iy2) / 2, image=icon)
                    else:
                        _content_text(927, row_y + 18, "S" if is_skin else "H", ("Segoe UI", 13, "bold"), fill="#f1c34e", anchor="center")

                    _content_text(974, row_y, analysis_type, ("Segoe UI", 15, "bold"), fill="#ffffff")
                    _content_text(974, row_y + 24, date, ("Segoe UI", 13), fill="#d8d0c6")
                    tag_x1, tag_y1, tag_x2, tag_y2 = _content_rect((1238, row_y + 5, 1388, row_y + 35))
                    self._draw_round_rect(
                        canvas,
                        tag_x1,
                        tag_y1,
                        tag_x2,
                        tag_y2,
                        radius=max(6, int(8 * content_scale)),
                        fill="#11170b" if is_skin else "#111724",
                        outline="#4f6823" if is_skin else "#31577b",
                        width=max(1, int(content_scale)),
                    )
                    _content_text(1313, row_y + 20, label, ("Segoe UI", 12), fill="#fff2c6", anchor="center")
                    _content_text(1420, row_y + 17, ">", ("Segoe UI", 20, "bold"), fill="#f6cf72", anchor="center")

                    if index < min(len(history), 4) - 1:
                        lx1, ly1 = _content_point(974, row_y + 50)
                        lx2, ly2 = _content_point(1428, row_y + 50)
                        canvas.create_line(lx1, ly1, lx2, ly2, fill="#2d2412", width=max(1, int(content_scale)))

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    source = Image.open(reference_path).convert("RGB")
                    content_img = source.crop((315, 0, 1536, 1024))
                    content_img.thumbnail((max(w - sidebar_w, 1), max(h, 1)), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(content_img)
                    canvas.content_photo = photo
                    canvas.create_image(sidebar_w, 0, image=photo, anchor="nw")
                except Exception:
                    canvas.create_rectangle(sidebar_w, 0, w, h, fill="#050505", outline="")

            _draw_live_dashboard_values()

            canvas._dashboard_hitboxes.update({
                "skin": _content_rect((350, 400, 865, 662)),
                "hair": _content_rect((885, 400, 1455, 662)),
            })

        canvas.bind("<Configure>", _on_resize)

    def _save_profile(self, profile_vars):
        username = self._current_username()
        if not username:
            return

        users = self._load_users()
        user = users.get(username)
        if not user:
            messagebox.showerror("Profile error", "Could not find the current user account.")
            return

        full_name = profile_vars["full_name"].get().strip()
        if not full_name:
            messagebox.showwarning("Missing details", "Full name is required.")
            return

        user["full_name"] = full_name
        user["date_of_birth"] = profile_vars["date_of_birth"].get().strip()
        user["gender"] = profile_vars["gender"].get().strip()
        user["phone"] = profile_vars["phone"].get().strip()
        user["email"] = profile_vars["email"].get().strip()
        self.current_user["full_name"] = full_name

        try:
            self._save_users(users)
        except OSError as exc:
            messagebox.showerror("Profile error", f"Could not save profile.\n\nDetails: {exc}")
            return

        messagebox.showinfo("Profile saved", "Your profile details were saved successfully.")
        self._show_profile_page(editing=False)

    def _show_profile_page(self, editing=False):
        self._clear_window()
        username = self._current_username()
        users = self._load_users()
        user = users.get(username, {})

        canvas = tk.Canvas(self, bg="#050505", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Profile fields setup
        profile_vars = {
            "full_name": tk.StringVar(value=user.get("full_name", "")),
            "date_of_birth": tk.StringVar(value=user.get("date_of_birth", "")),
            "gender": tk.StringVar(value=user.get("gender", "")),
            "phone": tk.StringVar(value=user.get("phone", "")),
            "email": tk.StringVar(value=user.get("email", "")),
        }

        fields = [
            ("Full Name", "full_name", "Enter full name"),
            ("Date of Birth", "date_of_birth", "DD/MM/YYYY"),
            ("Gender", "gender", "Male / Female / Other"),
            ("Phone Number", "phone", "Enter phone number"),
            ("Email", "email", "Enter email address"),
        ]

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            sidebar_hitboxes = self._draw_sidebar(canvas, w, h, active_tab="profile")
            canvas._profile_hitboxes = sidebar_hitboxes
            sidebar_w = sidebar_hitboxes["dashboard"][2]

            content_x = sidebar_w + 60
            canvas.create_text(content_x, 60, text="Account Profile", font=("Georgia", 36, "bold"), fill="#ffffff", anchor="nw")
            canvas.create_text(content_x, 115, text="Manage your personal details and journey settings.", font=("Segoe UI", 15), fill="#d8d0c6", anchor="nw")

            form_y = 180
            for i, (label, key, placeholder) in enumerate(fields):
                row_y = form_y + i * 95
                canvas.create_text(content_x, row_y, text=label, font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
                
                entry = tk.Entry(self, bg="#111111", fg="#f5f0e8", insertbackground="#f4bd4f", relief="solid", bd=1, font=("Georgia", 15))
                entry.insert(0, profile_vars[key].get() or placeholder)
                if not profile_vars[key].get():
                    entry.configure(fg="#8e867c")
                
                if key == "date_of_birth":
                    entry.configure(state="normal" if editing else "disabled")
                    canvas.create_window(content_x, row_y + 30, window=entry, width=240, height=45, anchor="nw")
                    
                    # Age field UI beside DOB
                    age_val = self._get_user_age_value()
                    age_str = f"{age_val} years" if age_val is not None else "---"
                    
                    canvas.create_text(content_x + 260, row_y, text="Age", font=("Segoe UI", 12, "bold"), fill="#f1c34e", anchor="nw")
                    age_entry = tk.Entry(self, bg="#111111", fg="#f5f0e8", relief="solid", bd=1, font=("Georgia", 15), justify="center")
                    age_entry.insert(0, age_str)
                    age_entry.configure(state="disabled")
                    canvas.create_window(content_x + 260, row_y + 30, window=age_entry, width=240, height=45, anchor="nw")
                else:
                    entry.configure(state="normal" if editing else "disabled")
                    canvas.create_window(content_x, row_y + 30, window=entry, width=500, height=45, anchor="nw")

            # Actions
            btn_y = form_y + len(fields) * 95 + 20
            if editing:
                def save():
                    self._save_profile(profile_vars)
                btn_save = tk.Button(self, text="Save Changes", command=save, bg="#d9a63a", fg="#111111", font=("Georgia", 13, "bold"), padx=30, pady=10, relief="flat", cursor="hand2")
                canvas.create_window(content_x, btn_y, window=btn_save, anchor="nw")
                
                btn_cancel = tk.Button(self, text="Cancel", command=lambda: self._show_profile_page(editing=False), bg="#11100d", fg="#f1c34e", font=("Segoe UI", 11, "bold"), padx=25, pady=8, relief="solid", bd=1, cursor="hand2")
                canvas.create_window(content_x + 200, btn_y + 2, window=btn_cancel, anchor="nw")
            else:
                btn_edit = tk.Button(self, text="Edit Profile", command=lambda: self._show_profile_page(editing=True), bg="#d9a63a", fg="#111111", font=("Georgia", 13, "bold"), padx=30, pady=10, relief="flat", cursor="hand2")
                canvas.create_window(content_x, btn_y, window=btn_edit, anchor="nw")

                btn_delete = tk.Button(
                    self,
                    text="Delete Account",
                    command=self._delete_current_account,
                    bg="#7f1d1d",
                    fg="#ffffff",
                    activebackground="#b91c1c",
                    activeforeground="#ffffff",
                    font=("Segoe UI", 11, "bold"),
                    padx=25,
                    pady=9,
                    relief="flat",
                    cursor="hand2",
                )
                canvas.create_window(content_x + 180, btn_y + 1, window=btn_delete, anchor="nw")

        def _on_click(event):
            boxes = getattr(canvas, "_profile_hitboxes", {})
            for key, rect in boxes.items():
                if rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                    if key == "dashboard": self._build_dashboard_page()
                    elif key == "sidebar_skin": self._open_skin_form()
                    elif key == "sidebar_hair": self._open_hair_form()
                    elif key == "history": self._show_history_reports()
                    elif key == "profile": self._show_profile_page()
                    elif key == "settings": self._show_settings_page()
                    elif key == "logout": self._confirm_logout()
                    return

        canvas.bind("<Configure>", _on_resize)
        canvas.bind("<Button-1>", _on_click)


    def _delete_current_account(self):
        username = self._current_username()
        if not username:
            return

        display_name = self._get_display_name()
        confirmed = messagebox.askyesno(
            "Delete account",
            f"Delete {display_name}'s account permanently?\n\nThis will remove the account and all saved history reports.",
        )
        if not confirmed:
            return

        users = self._load_users()
        if username not in users:
            messagebox.showerror("Delete failed", "Could not find the current user account.")
            return

        del users[username]
        try:
            self._save_users(users)
        except OSError as exc:
            messagebox.showerror("Delete failed", f"Could not delete account.\n\nDetails: {exc}")
            return

        self.current_user = None
        messagebox.showinfo("Account deleted", "Your account has been deleted.")
        self._build_login_page()

    def _show_history_reports(self):
        self._clear_window()
        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        history = self._analysis_history()

        def _on_resize(event):
            canvas.delete("all")
            canvas._history_delete_hitboxes = {}
            w, h = event.width, event.height
            sidebar_hitboxes = self._draw_sidebar(canvas, w, h, active_tab="history")
            canvas._history_hitboxes = sidebar_hitboxes
            sidebar_w = sidebar_hitboxes["dashboard"][2]

            content_x = sidebar_w + 60
            canvas.create_text(content_x, 60, text="History Reports", font=("Georgia", 36, "bold"), fill="#ffffff", anchor="nw")
            
            x1, y1 = content_x, 150
            x2 = w - 60
            canvas.create_rectangle(x1, y1, x2, h - 60, fill="#0c0c0c", outline="#9f7a26", width=1)

            if not history:
                canvas.create_text(x1 + 30, y1 + 30, text="No reports yet.", font=("Segoe UI", 16), fill="#ffffff", anchor="nw")
                return

            y = y1 + 30
            for index, item in enumerate(history[:10], start=1):
                title = "Skin Analysis" if item.get("type") == "skin" else "Hair Analysis"
                canvas.create_text(x1 + 30, y, text=f"{index:02d}  {title}", font=("Segoe UI", 16, "bold"), fill="#ffffff", anchor="nw")
                canvas.create_text(x1 + 330, y, text=item.get("label", ""), font=("Segoe UI", 14), fill="#f1c34e", anchor="nw")
                
                delete_box = (x2 - 100, y, x2 - 40, y + 35)
                canvas._history_delete_hitboxes[index-1] = delete_box
                canvas.create_rectangle(*delete_box, fill="#1a0909", outline="#f1c34e")
                canvas.create_text((delete_box[0]+delete_box[2])/2, (delete_box[1]+delete_box[3])/2, text="Del", fill="#ffffff")
                y += 55

        def _on_click(event):
            # Check sidebar
            boxes = getattr(canvas, "_history_hitboxes", {})
            for key, rect in boxes.items():
                if rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                    if key == "dashboard": self._build_dashboard_page()
                    elif key == "sidebar_skin": self._open_skin_form()
                    elif key == "sidebar_hair": self._open_hair_form()
                    elif key == "history": self._show_history_reports()
                    elif key == "profile": self._show_profile_page()
                    elif key == "settings": self._show_settings_page()
                    elif key == "logout": self._confirm_logout()
                    return
            
            # Check delete
            d_boxes = getattr(canvas, "_history_delete_hitboxes", {})
            for idx, rect in d_boxes.items():
                if rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                    self._delete_history_report(idx)
                    return

        canvas.bind("<Configure>", _on_resize)
        canvas.bind("<Button-1>", _on_click)

    def _delete_history_report(self, history_index):
        username = self._current_username()
        if not username:
            return

        users = self._load_users()
        user = users.get(username)
        if not user:
            return

        history = user.get("analysis_history", [])
        if not isinstance(history, list) or history_index < 0 or history_index >= len(history):
            return

        report = history[history_index]
        report_title = "Skin Analysis" if report.get("type") == "skin" else "Hair Analysis"
        if not messagebox.askyesno("Delete report", f"Delete this {report_title} from history?"):
            return

        del history[history_index]
        try:
            self._save_users(users)
        except OSError as exc:
            messagebox.showerror("Delete failed", f"Could not delete the report.\n\nDetails: {exc}")
            return

        self._show_history_reports()

    def _build_selection_page(self):
        self._clear_window()
        self.hair_fields = {}
        self.skin_fields = {}
        self.skin_image_path = tk.StringVar(value="")

        self._build_page_header(
            f"Logged in as {self._get_display_name()}. Select which recommendation form you want to open."
        )

        content = ttk.Frame(self, padding=28)
        content.pack(fill="both", expand=True)

        dashboard = ttk.Frame(content)
        dashboard.pack(fill="both", expand=True)

        overview = ttk.Frame(dashboard, style="Panel.TFrame", padding=22)
        overview.pack(fill="x", pady=(0, 18))

        ttk.Label(overview, text="Personalized care recommendations", style="Panel.TLabel", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(
            overview,
            text="Choose a care pathway and complete the profile to receive suitable skin or hair care suggestions.",
            style="Muted.Panel.TLabel",
            wraplength=760,
        ).pack(anchor="w", pady=(4, 0))

        cards = ttk.Frame(dashboard)
        cards.pack(fill="both", expand=True)
        self._build_choice_card(
            cards,
            "Skin Recommendation",
            "Detect concern from an uploaded skin image, then match safe remedies from the dataset.",
            "Acne",
            COLORS["skin"],
            self._open_skin_form,
        ).pack(side="left", fill="both", expand=True, padx=(0, 12))
        self._build_choice_card(
            cards,
            "Hair Recommendation",
            "Match hair concern, routine, and treatment history to relevant care suggestions.",
            "DrySkin",
            COLORS["hair"],
            self._open_hair_form,
        ).pack(side="left", fill="both", expand=True, padx=(12, 0))

    def _dataset_metrics(self):
        skin_images = 0
        skin_rows = 0
        hair_rows = 0
        if SKIN_IMAGE_DIR.exists():
            skin_images = len([path for path in SKIN_IMAGE_DIR.rglob("*") if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}])
        try:
            with (SKIN_IMAGE_DIR / "skin_recommendation_dataset.csv").open(encoding="utf-8") as skin_file:
                skin_rows = max(sum(1 for _ in skin_file) - 1, 0)
        except OSError:
            skin_rows = 0
        try:
            with (DATASET_DIR / "hair" / "hair_recommendation_dataset.csv").open(encoding="utf-8") as hair_file:
                hair_rows = max(sum(1 for _ in hair_file) - 1, 0)
        except OSError:
            hair_rows = 0

        return [
            ("skin dataset rows", str(skin_rows)),
            ("hair dataset rows", str(hair_rows)),
            ("local skin images", str(skin_images)),
        ]

    def _build_choice_card(self, parent, title, description, image_concern, accent, command):
        card = ttk.Frame(parent, style="Panel.TFrame", padding=0)

        image_path = self._card_image_for_title(title)
        photo = self._load_photo(image_path, (460, 210))
        if photo:
            tk.Label(card, image=photo, bg=COLORS["surface"]).pack(fill="x")
        else:
            placeholder = tk.Frame(card, bg=COLORS["surface_alt"], height=210)
            placeholder.pack(fill="x")
            placeholder.pack_propagate(False)
            tk.Label(
                placeholder,
                text=f"Add {title.split()[0].lower()}-care image",
                bg=COLORS["surface_alt"],
                fg=COLORS["muted"],
                font=("Segoe UI", 11, "bold"),
            ).pack(expand=True)

        body = ttk.Frame(card, style="Panel.TFrame", padding=22)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=title, style="Panel.TLabel", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(body, text=description, style="Muted.Panel.TLabel", wraplength=380).pack(anchor="w", pady=(6, 18))
        ttk.Button(body, text=f"Open {title}", style="Primary.TButton", command=command).pack(anchor="w")
        return card

    @staticmethod
    def _build_result_box(parent, title):
        ttk.Label(parent, text=title, style="Panel.TLabel", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))
        text = tk.Text(parent, bg=COLORS["result_bg"], fg=COLORS["ink"], font=("Segoe UI", 10), wrap="word", relief="flat", padx=14, pady=14, state="disabled")
        text.pack(fill="both", expand=True)
        return text

    def _show_results_page(self, title, msg):
        self._clear_window()
        canvas = tk.Canvas(self, bg="#050505", highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            sidebar_hitboxes = self._draw_sidebar(canvas, w, h)
            canvas._result_hitboxes = sidebar_hitboxes
            sidebar_w = sidebar_hitboxes["dashboard"][2]

            content_x = sidebar_w + 60
            canvas.create_text(content_x, 60, text=title, font=("Georgia", 36, "bold"), fill="#f6cf72", anchor="nw")
            
            box_y = 150
            canvas.create_rectangle(content_x, box_y, w - 60, h - 60, fill="#0c0a07", outline="#9f7a26")
            
            # Text inside box
            res_text = tk.Text(self, bg="#0c0a07", fg="#f7ead0", font=("Georgia", 14), wrap="word", relief="flat", padx=30, pady=30)
            res_text.insert("1.0", msg)
            res_text.configure(state="disabled")
            canvas.create_window(content_x + 5, box_y + 5, window=res_text, width=w-sidebar_w-130, height=h-box_y-70, anchor="nw")

        def _on_click(event):
            boxes = getattr(canvas, "_result_hitboxes", {})
            for key, rect in boxes.items():
                if rect[0] <= event.x <= rect[2] and rect[1] <= event.y <= rect[3]:
                    if key == "dashboard": self._build_dashboard_page()
                    elif key == "sidebar_skin": self._open_skin_form()
                    elif key == "sidebar_hair": self._open_hair_form()
                    elif key == "history": self._show_history_reports()
                    elif key == "profile": self._show_profile_page()
                    elif key == "settings": self._show_settings_page()
                    elif key == "logout": self._confirm_logout()
                    return

        canvas.bind("<Configure>", _on_resize)
        canvas.bind("<Button-1>", _on_click)

    def _open_hair_form(self):
        questions = [
            {"field": "recommend_for", "label": "Recommend for", "options": ["Self", "Others"]},
            {"field": "main_concern", "label": "What is your main hair concern?", "options": HAIR_OPTIONS["main_concern"]},
            {"field": "age_group", "label": "What is your age group?", "options": HAIR_OPTIONS["age_group"]},
            {"field": "natural_hair_type", "label": "What is your natural hair type?", "options": HAIR_OPTIONS["natural_hair_type"]},
            {"field": "wash_frequency", "label": "How often do you wash your hair?", "options": HAIR_OPTIONS["wash_frequency"]},
            {"field": "oil_usage", "label": "How frequently do you use oil?", "options": HAIR_OPTIONS["oil_usage"]},
            {"field": "previous_treatment", "label": "Have you had any previous treatments?", "options": HAIR_OPTIONS["previous_treatment"]},
        ]
        self._build_analysis_chat("hair", questions)

    def _open_skin_form(self):
        questions = [
            {"field": "recommend_for", "label": "Recommend for", "options": ["Self", "Others"]},
            {"field": "age_group", "label": "What is your age group?", "options": SKIN_OPTIONS["age_group"]},
            {"field": "skin_type", "label": "What is your skin type?", "options": SKIN_OPTIONS["skin_type"]},
            {"field": "main_concerns", "label": "Select your main skin concern(s).", "options": SKIN_CONCERNS, "multi": True},
            {"field": "past_treatments", "label": "Any past medical treatments?", "options": SKIN_OPTIONS["past_treatments"]},
            {"field": "sun_exposure", "label": "What is your typical sun exposure level?", "options": SKIN_OPTIONS["sun_exposure"]},
            {"field": "water_intake", "label": "How is your daily water intake?", "options": SKIN_OPTIONS["water_intake"]},
            {"field": "food_habit", "label": "How is your food habit or diet?", "options": SKIN_OPTIONS["food_habit"]},
            {"field": "image", "label": "Would you like to upload a skin image?", "options": ["Upload Skin Image", "Skip"]},
            {"field": "has_allergies", "label": "Any ingredients you are allergic to?", "options": ["Yes", "No"]},
            {"field": "allergic_ingredients", "label": "Please specify the ingredients you are allergic to:", "text": True, "placeholder": "Example: Lemon, Honey"},
        ]
        self._build_analysis_chat("skin", questions)

    def _build_analysis_chat(self, kind, questions):
        self._clear_window()

        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        
        reference_path = UI_ASSET_DIR / "analysis_chat_reference.png"
        reference_size = (1536, 1024)
        
        # Pre-fill age group if available and it's for Self
        answers = {}
        age_group = self._get_user_age_group()
        # We'll check if it's 'Self' later when recommend_for is answered, 
        # but for now we can pre-set it. If they choose 'Others', we'll clear it.
        
        selections = set()
        state = {"index": 0, "hitboxes": {}, "entry": None}

        def _scale(w, h):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            return scale, 0, 0

        def _pt(w, h, x, y):
            scale, ox, oy = _scale(w, h)
            return ox + x * scale, oy + y * scale

        def _rect(w, h, r):
            x1, y1 = _pt(w, h, r[0], r[1])
            x2, y2 = _pt(w, h, r[2], r[3])
            return x1, y1, x2, y2

        def _font(w, h, family, size, *extra):
            scale, _, _ = _scale(w, h)
            return (family, max(8, int(size * scale)), *extra)

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _clean_entry():
            entry = state.get("entry")
            if entry is not None:
                try:
                    entry.destroy()
                except tk.TclError:
                    pass
                state["entry"] = None

        def _submit_text():
            q = questions[state["index"]]
            entry = state.get("entry")
            value = entry.get().strip() if entry else ""
            answers[q["field"]] = value or "None"
            _next_question()

        def _upload_image():
            file_path = filedialog.askopenfilename(
                title="Choose skin image",
                filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")],
            )
            if file_path:
                answers["image"] = file_path
                _next_question()

        def _next_question():
            _clean_entry()
            
            # Special case: if we just answered 'recommend_for'
            q_current = questions[state["index"]]
            if q_current["field"] == "recommend_for":
                if answers.get("recommend_for") == "Self":
                    age_group = self._get_user_age_group()
                    if age_group:
                        answers["age_group"] = age_group
                else:
                    # If for others, make sure age_group is NOT pre-filled
                    if "age_group" in answers:
                        del answers["age_group"]
            
            if q_current["field"] == "has_allergies":
                if answers.get("has_allergies") == "No":
                    answers["allergic_ingredients"] = "None"
                else:
                    # If they select Yes, ensure they are asked (clear auto-filled "None")
                    if answers.get("allergic_ingredients") == "None":
                        del answers["allergic_ingredients"]

            state["index"] += 1
            selections.clear()
            
            # Skip questions that already have an answer
            while state["index"] < len(questions) and questions[state["index"]]["field"] in answers:
                state["index"] += 1

            if state["index"] >= len(questions):
                self._submit_analysis_answers(kind, answers)
                return
            _render()

        def _prev_question():
            if state["index"] > 0:
                _clean_entry()
                state["index"] -= 1
                
                # Skip backward over questions that were auto-filled or conditionally skipped
                while state["index"] > 0:
                    q = questions[state["index"]]
                    is_auto_age = (q["field"] == "age_group" and self._get_user_age_group() is not None and answers.get("recommend_for") == "Self")
                    is_auto_allergy = (q["field"] == "allergic_ingredients" and answers.get("has_allergies") == "No")
                    
                    if is_auto_age or is_auto_allergy:
                        state["index"] -= 1
                    else:
                        break
                
                selections.clear()
                q = questions[state["index"]]
                if q.get("multi"):
                    val = answers.get(q["field"], "")
                    if val:
                        for s in val.split(","):
                            selections.add(s)
                _render()

        def _handle_click(event):
            for key, rect in state.get("hitboxes", {}).items():
                if not _inside(rect, event.x, event.y):
                    continue
                if key == "dashboard":
                    self._build_dashboard_page()
                    return
                if key == "sidebar_skin":
                    self._open_skin_form()
                    return
                if key == "sidebar_hair":
                    self._open_hair_form()
                    return
                if key == "history":
                    self._show_history_reports()
                    return
                if key == "profile":
                    self._show_profile_page()
                    return
                if key == "settings":
                    self._show_settings_page()
                    return
                if key == "logout":
                    self._confirm_logout()
                    return
                if key == "back":
                    _prev_question()
                    return
                if key == "next_multi":
                    if not selections:
                        messagebox.showwarning("Select an option", "Please select at least one option.")
                        return
                    q = questions[state["index"]]
                    answers[q["field"]] = ",".join(selections)
                    _next_question()
                    return
                if key == "send_text":
                    _submit_text()
                    return
                if key == "upload_image":
                    _upload_image()
                    return
                if key.startswith("option:"):
                    option = key.split(":", 1)[1]
                    q = questions[state["index"]]
                    if q.get("field") == "image" and option == "Upload Skin Image":
                        _upload_image()
                        return
                    if q.get("field") == "image" and option == "Skip":
                        answers["image"] = "skip"
                        _next_question()
                        return
                    if q.get("multi"):
                        if option in selections:
                            selections.remove(option)
                        else:
                            selections.add(option)
                        _render()
                    else:
                        answers[q["field"]] = option
                        _next_question()
                    return

        canvas.bind("<Button-1>", _handle_click)

        def _draw_bg(w, h, sidebar_w):
            if Image is None or ImageTk is None or not reference_path.exists():
                canvas.create_rectangle(sidebar_w, 0, w, h, fill="#050505", outline="")
                return
            try:
                bg_image = Image.open(reference_path).convert("RGB")
                # Crop content part
                content_img = bg_image.crop((315, 0, 1536, 1024))
                content_img.thumbnail((max(w - sidebar_w, 1), max(h, 1)), Image.Resampling.LANCZOS)
                
                photo = ImageTk.PhotoImage(content_img)
                canvas.bg_photo = photo
                canvas.create_image(sidebar_w, 0, image=photo, anchor="nw")
            except Exception:
                canvas.create_rectangle(sidebar_w, 0, w, h, fill="#050505", outline="")

        def _draw_text(w, h, x, y, text, size=16, family="Segoe UI", fill="#ffffff", anchor="nw", weight=None):
            extra = (weight,) if weight else ()
            canvas.create_text(*_pt(w, h, x, y), text=text, fill=fill, anchor=anchor, font=_font(w, h, family, size, *extra), justify="left")

        def _render(event=None):
            _clean_entry()
            canvas.delete("all")
            w = canvas.winfo_width() or 1200
            h = canvas.winfo_height() or 800
            
            # Draw Sidebar
            sidebar_hitboxes = self._draw_sidebar(canvas, w, h, active_tab="sidebar_skin" if kind=="skin" else "sidebar_hair")
            state["hitboxes"] = sidebar_hitboxes
            sidebar_w = sidebar_hitboxes["dashboard"][2]
            
            _draw_bg(w, h, sidebar_w)

            title = "Skin Analysis Chatbot" if kind == "skin" else "Hair Analysis Chatbot"
            subtitle = "Let's understand your skin better" if kind == "skin" else "Let's understand your hair better"
            q = questions[state["index"]]
            step = state["index"] + 1
            total = len(questions)
            percent = int((step - 1) / total * 100)

            # Shift dynamic masks for sidebar
            offset_x = 0
            # Dynamic masks to cover all sample UI elements from the reference image.
            for r in [
                (315, 0, 1536, 380),      # Top area (Header, Greeting, Progress)
                (315, 380, 500, 1024),    # Left area (History)
                (1225, 380, 1536, 1024),  # Right area
                (350, 960, 1225, 1024)    # Bottom area (Updated for larger card)
            ]:
                canvas.create_rectangle(*_rect(w, h, r), fill="#050505", outline="#050505")

            _draw_text(w, h, 355, 38, title, size=34, family="Georgia", weight="bold")
            _draw_text(w, h, 355, 94, subtitle, size=18, fill="#f1c34e")
            _draw_text(w, h, 355, 164, f"Step {step} of {total}", size=14, fill="#fff2c6")
            _draw_text(w, h, 975, 164, f"{percent}% Completed", size=14, fill="#fff2c6")
            px1, py1, px2, py2 = _rect(w, h, (485, 166, 960, 178))
            self._draw_round_rect(canvas, px1, py1, px2, py2, 8, fill="#211d12", outline="#3f3315")
            fill_x = px1 + (px2 - px1) * max(0.04, (step - 1) / total)
            self._draw_round_rect(canvas, px1, py1, fill_x, py2, 8, fill="#f1c34e", outline="#f1c34e")

            display_name = self._get_display_name().split()[0]
            _draw_text(w, h, 1260, 32, f"Hello, {display_name}!", size=19, family="Georgia", weight="bold")
            _draw_text(w, h, 1265, 128, datetime.now().strftime("%b %d, %Y"), size=17, family="Georgia", fill="#fff2c6")

            _draw_text(w, h, 475, 228, f"Hi! I'm your {title.replace(' Chatbot', '')} Assistant.", size=18)
            _draw_text(w, h, 475, 266, "I'll ask one question at a time and prepare your final result.", size=16)
            _draw_text(w, h, 475, 312, "Choose the best answer below.", size=16, fill="#fff2c6")

            card = _rect(w, h, (350, 385, 1225, 960))
            self._draw_round_rect(canvas, *card, 22, fill="#070707", outline="#7b5d21")
            _draw_text(w, h, 375, 410, f"{step}. {q['label']}", size=23, family="Georgia", weight="bold")

            if q.get("text"):
                ex1, ey1, ex2, ey2 = _rect(w, h, (385, 510, 1105, 565))
                self._draw_round_rect(canvas, ex1, ey1, ex2, ey2, 14, fill="#101010", outline="#6f551e")
                entry = tk.Entry(self, bg="#101010", fg="#f5f0e8", insertbackground="#f1c34e", relief="flat", font=("Georgia", max(11, int(16 * _scale(w, h)[0]))))
                curr_val = answers.get(q["field"], "")
                if curr_val and curr_val != "None":
                    entry.insert(0, curr_val)
                else:
                    entry.insert(0, q.get("placeholder", "Type your answer"))
                state["entry"] = entry
                canvas.create_window(ex1 + 18, (ey1 + ey2) / 2, window=entry, width=max(180, ex2 - ex1 - 36), height=max(28, ey2 - ey1 - 12), anchor="w")
                sx1, sy1, sx2, sy2 = _rect(w, h, (1125, 510, 1200, 565))
                self._draw_round_rect(canvas, sx1, sy1, sx2, sy2, 18, fill="#b88620", outline="#f1c34e")
                _draw_text(w, h, 1162, 526, "Send", size=13, anchor="center", weight="bold")
                state["hitboxes"]["send_text"] = (sx1, sy1, sx2, sy2)
                entry.bind("<Return>", lambda e: _submit_text())
            else:
                options = q.get("options", [])
                longest_option = max((len(str(option)) for option in options), default=0)
                cols = 2 if longest_option > 28 else (4 if len(options) <= 4 else 3)
                start_x, start_y = 385, 460
                card_w = 390 if cols == 2 else (180 if cols == 4 else 245)
                card_h = 130 if cols == 2 else 120
                gap_x = 28
                gap_y = 28
                for i, option in enumerate(options):
                    col = i % cols
                    row = i // cols
                    x1, y1 = start_x + col * (card_w + gap_x), start_y + row * (card_h + gap_y)
                    x2, y2 = x1 + card_w, y1 + card_h
                    rx1, ry1, rx2, ry2 = _rect(w, h, (x1, y1, x2, y2))
                    ans_val = answers.get(q["field"], "")
                    selected = option in selections or option == ans_val
                    fill = "#181206" if selected else "#0d0d0d"
                    outline = "#f1c34e" if selected else "#3f3729"
                    self._draw_round_rect(canvas, rx1, ry1, rx2, ry2, 16, fill=fill, outline=outline)
                    label_width = int(card_w * _scale(w, h)[0] * 0.82)
                    canvas.create_text(
                        *_pt(w, h, x1 + card_w / 2, y1 + 42),
                        text=option,
                        fill="#f1c34e" if selected else "#ffffff",
                        anchor="center",
                        font=_font(w, h, "Segoe UI", 13 if longest_option > 28 else 15),
                        width=max(90, label_width),
                        justify="center",
                    )
                    _draw_text(w, h, x1 + card_w / 2, y1 + (92 if cols == 2 else 78), "selected" if selected else "tap to choose", size=11, anchor="center", fill="#f1c34e" if selected else "#a9a19a")
                    state["hitboxes"][f"option:{option}"] = (rx1, ry1, rx2, ry2)

                if q.get("multi"):
                    nx1, ny1, nx2, ny2 = _rect(w, h, (980, 885, 1190, 935))
                    self._draw_round_rect(canvas, nx1, ny1, nx2, ny2, 18, fill="#b88620", outline="#f1c34e")
                    _draw_text(w, h, 1085, 900, "Next", size=16, anchor="center", weight="bold")
                    state["hitboxes"]["next_multi"] = (nx1, ny1, nx2, ny2)

            if state["index"] > 0:
                bx1, by1, bx2, by2 = _rect(w, h, (385, 885, 595, 935))
                self._draw_round_rect(canvas, bx1, by1, bx2, by2, 18, fill="#1a1a1a", outline="#f1c34e")
                _draw_text(w, h, 490, 900, "Back", size=16, anchor="center", weight="bold")
                state["hitboxes"]["back"] = (bx1, by1, bx2, by2)

        canvas.bind("<Configure>", _render)
        
        # Initial skip if needed (though recommend_for is usually first)
        while state["index"] < len(questions) and questions[state["index"]]["field"] in answers:
            state["index"] += 1
            
        canvas.after(50, _render)

    def _submit_analysis_answers(self, kind, answers):
        save_to_history = answers.get("recommend_for") == "Self"

        if kind == "hair":
            response = self._post_to_backend("/predict_hair", data=answers)
            if not response:
                self._build_dashboard_page()
                return
            msg = "Analysis Complete:\n\n" + self._format_recommendations(response.get("recommendations", []))
            if save_to_history:
                self._record_analysis("hair", answers.get("main_concern") or "Hair Analysis", score=78)
            self._show_results_page("Hair Analysis Result", msg)
            return

        files = None
        if answers.get("image") and answers.get("image") != "skip":
            try:
                files = {"image": open(answers["image"], "rb")}
            except OSError as exc:
                messagebox.showerror("Image error", f"Could not open selected image.\n\nDetails: {exc}")
                self._build_dashboard_page()
                return

        response = self._post_to_backend("/predict_skin", data=answers, files=files)
        if files:
            files["image"].close()
        if not response:
            self._build_dashboard_page()
            return

        detected_concern = response.get("detected_concern")
        msg = f"Analysis Complete:\nImage Status: {response.get('image_status', 'No image status returned.')}\n"
        if detected_concern:
            msg += f"Detected concern: {detected_concern} ({response.get('image_confidence', 0)}% confidence)\n"
        msg += "\n" + self._format_recommendations(response.get("recommendations", []))
        label = detected_concern or answers.get("main_concerns") or answers.get("skin_type") or "Skin Analysis"
        confidence = response.get("image_confidence")
        score = int(confidence) if isinstance(confidence, (int, float)) and confidence else 76
        if save_to_history:
            self._record_analysis("skin", label, score=score)
        self._show_results_page("Skin Analysis Result", msg)

    def _post_to_backend(self, endpoint, data, files=None):
        try:
            response = requests.post(
                f"{API_BASE_URL}{endpoint}",
                data=data,
                files=files,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as exc:
            messagebox.showerror(
                "Backend unavailable",
                "Could not connect to the Flask backend.\n\n"
                "Restart the desktop app, or start it with: python backend/app.py\n\n"
                f"Details: {exc}",
            )
            return None

        try:
            payload = response.json()
        except ValueError:
            messagebox.showerror("Backend error", f"Flask returned an invalid response ({response.status_code}).")
            return None

        if not response.ok:
            messagebox.showerror("Backend error", payload.get("error", f"Request failed with status {response.status_code}."))
            return None

        return payload

    @staticmethod
    def _format_recommendations(recommendations):
        if not recommendations:
            return "No recommendations returned by the backend."

        lines = []
        for index, item in enumerate(recommendations, start=1):
            remedy_name = item.get('remedy', '')
            preparation = item.get('preparation', '')
            duration = item.get('usage_duration', '')
            freq = item.get('times_per_week', '')
            
            how_to = remedy_name
            details = []
            if preparation:
                details.append(preparation)
            if duration:
                details.append(f"keep for {duration}")
            if freq:
                if freq.isdigit():
                    details.append(f"use {freq} times a week")
                else:
                    details.append(f"use {freq}")
                    
            if details:
                how_to += f" - {', '.join(details).capitalize()}."

            lines.extend(
                [
                    f"Recommendation {index}",
                    f"Concern: {item.get('main_concern', 'Selected profile')}",
                    f"Ingredients: {item['ingredients']}",
                    f"How to use: {how_to}",
                    "",
                ]
            )
        return "\n".join(lines).strip()

    @staticmethod
    def _set_result(text_widget, value):
        text_widget.configure(state="normal")
        text_widget.delete("1.0", tk.END)
        text_widget.insert(tk.END, value)
        text_widget.configure(state="disabled")


def backend_is_running():
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=2)
    except requests.RequestException:
        return False

    return response.ok


def start_embedded_backend():
    if backend_is_running():
        return

    from backend.app import app as flask_app

    server = make_server(BACKEND_HOST, BACKEND_PORT, flask_app)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    for _ in range(20):
        if backend_is_running():
            return
        time.sleep(0.25)

    raise RuntimeError("Flask backend could not start.")


if __name__ == "__main__":
    start_embedded_backend()
    app = RecommendationDesktopApp()
    app.mainloop()
