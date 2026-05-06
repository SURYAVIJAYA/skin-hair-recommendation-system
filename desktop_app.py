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
            title="Choose skin image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")],
        )
        if file_path:
            self._handle_answer(file_path, f"[Uploaded Image]")

    def _handle_answer(self, value, display_text):
        self.options_frame.pack_forget()
        for widget in self.options_frame.winfo_children():
            widget.destroy()
        
        self._append_message("You", display_text)
        q = self.questions[self.current_q]
        if value != "skip":
            self.answers[q["field"]] = value
        self.current_q += 1
        self._next_question()



class CareChatbot(ttk.Frame):
    def __init__(self, parent, title, questions, done_callback, app_ref):
        super().__init__(parent, padding=12)
        self.app_ref = app_ref
        self.title = title
        self.questions = questions
        self.done_callback = done_callback
        self.answers = {}
        self.current_q = 0
        
        header = ttk.Frame(self)
        header.pack(fill="x")
        ttk.Label(header, text=title, style="Panel.TLabel", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(header, text="Please answer the following questions.", style="Muted.Panel.TLabel").pack(anchor="w", pady=(0, 10))
        
        self.chat_area = tk.Text(self, state="disabled", wrap="word", bg=COLORS["surface"], fg=COLORS["ink"], font=("Segoe UI", 11), borderwidth=0, padx=12, pady=12)
        self.chat_area.pack(fill="both", expand=True, pady=(0, 10))
        
        self.controls_area = ttk.Frame(self, style="Soft.TFrame", padding=12)
        self.controls_area.pack(fill="x")
        
        # Configure text tags
        self.chat_area.tag_configure("bot_name", font=("Segoe UI", 11, "bold"), foreground=COLORS["primary"])
        self.chat_area.tag_configure("user_name", font=("Segoe UI", 11, "bold"), foreground=COLORS["accent"])
        self.chat_area.tag_configure("msg", font=("Segoe UI", 11))
        
        self._next_question()

    def _append_message(self, sender, text):
        self.chat_area.configure(state="normal")
        tag = "bot_name" if sender == "Bot" else "user_name"
        self.chat_area.insert("end", f"{sender}: ", tag)
        self.chat_area.insert("end", f"{text}\n\n", "msg")
        self.chat_area.configure(state="disabled")
        self.chat_area.see("end")
        
    def _next_question(self):
        for widget in self.controls_area.winfo_children():
            widget.destroy()
            
        if self.current_q >= len(self.questions):
            self._append_message("Bot", "Thank you! Generating your recommendation...")
            self.done_callback(self.answers)
            return

        q = self.questions[self.current_q]
        self._append_message("Bot", q["label"])
        
        if q["field"] == "image":
            ttk.Button(self.controls_area, text="Upload Skin Image", command=self._upload_image).pack(side="left", padx=5)
            ttk.Button(self.controls_area, text="Skip", command=lambda: self._handle_answer("skip", "Skipped image upload")).pack(side="left", padx=5)
        elif q["field"] == "allergic_ingredients":
            entry = ttk.Entry(self.controls_area, width=50)
            entry.pack(side="left", padx=5, fill="x", expand=True)
            ttk.Button(self.controls_area, text="Send", style="Primary.TButton", command=lambda: self._handle_answer(entry.get(), entry.get() or "None")).pack(side="left", padx=5)
        elif q.get("multi"):
            ttk.Label(self.controls_area, text="Select multiple:").pack(side="top", anchor="w")
            listbox_frame = ttk.Frame(self.controls_area)
            listbox_frame.pack(side="top", fill="x", expand=True)
            
            scrollbar = ttk.Scrollbar(listbox_frame)
            scrollbar.pack(side="right", fill="y")
            
            self.listbox = tk.Listbox(listbox_frame, selectmode=tk.MULTIPLE, height=6, yscrollcommand=scrollbar.set, bg=COLORS["surface"], fg=COLORS["ink"], font=("Segoe UI", 10))
            for opt in q["options"]:
                self.listbox.insert("end", opt)
            self.listbox.pack(side="left", fill="x", expand=True)
            scrollbar.config(command=self.listbox.yview)
            
            def on_submit():
                sel_indices = self.listbox.curselection()
                if not sel_indices:
                    from tkinter import messagebox
                    messagebox.showwarning("Warning", "Select at least one option!")
                    return
                sel_vals = [q["options"][i] for i in sel_indices]
                self._handle_answer(",".join(sel_vals), ", ".join(sel_vals))
            ttk.Button(self.controls_area, text="Confirm Selection", style="Primary.TButton", command=on_submit).pack(side="top", pady=5)
        else:
            for i, opt in enumerate(q["options"]):
                ttk.Button(self.controls_area, text=opt, command=lambda o=opt: self._handle_answer(o, o)).grid(row=i//3, column=i%3, padx=5, pady=5, sticky="ew")
            for j in range(3):
                self.controls_area.grid_columnconfigure(j, weight=1)

    def _upload_image(self):
        from tkinter import filedialog
        file_path = filedialog.askopenfilename(
            title="Choose skin image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")],
        )
        if file_path:
            self._handle_answer(file_path, f"[Uploaded Image]")

    def _handle_answer(self, value, display_text):
        self._append_message("You", display_text)
        q = self.questions[self.current_q]
        if value != "skip":
            self.answers[q["field"]] = value
        self.current_q += 1
        self._next_question()

class RecommendationDesktopApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("glow vth flow")
        self.geometry("1120x896")
        self.minsize(920, 736)

        self.hair_fields = {}
        self.skin_fields = {}
        self.skin_image_path = tk.StringVar(value="")
        self._image_refs = []
        self.current_user = None

        self.configure(bg=COLORS["bg"])
        self._configure_styles()
        self._build_home_page()

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Panel.TFrame", background=COLORS["surface"], borderwidth=1, relief="solid")
        style.configure("Soft.TFrame", background=COLORS["surface_alt"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["ink"], font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["ink"], font=("Segoe UI", 22, "bold"))
        style.configure("Hero.TLabel", background=COLORS["surface"], foreground=COLORS["ink"], font=("Segoe UI", 24, "bold"))
        style.configure("Subtitle.TLabel", background=COLORS["bg"], foreground=COLORS["muted"], font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background=COLORS["surface"], foreground=COLORS["ink"], font=("Segoe UI", 10))
        style.configure("Muted.Panel.TLabel", background=COLORS["surface"], foreground=COLORS["muted"], font=("Segoe UI", 9))
        style.configure("Soft.TLabel", background=COLORS["surface_alt"], foreground=COLORS["ink"], font=("Segoe UI", 10))
        style.configure("Metric.TLabel", background=COLORS["surface_alt"], foreground=COLORS["primary_dark"], font=("Segoe UI", 15, "bold"))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=(14, 9))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10), foreground=COLORS["bg"], background=COLORS["primary"], bordercolor=COLORS["primary"])
        style.map("Primary.TButton", background=[("active", COLORS["primary_dark"])], foreground=[("active", COLORS["bg"])])
        style.configure("Ghost.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8), foreground=COLORS["primary_dark"], background=COLORS["surface"], bordercolor=COLORS["line"])
        style.map("Ghost.TButton", background=[("active", COLORS["surface_alt"])], foreground=[("active", COLORS["accent"])])
        style.configure("TCombobox", padding=(8, 6))
        style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=(18, 10))
        style.configure("TEntry", padding=(8, 6))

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
        self._reset_images()
        for widget in self.winfo_children():
            widget.destroy()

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
                "label": label or "Completed",
                "score": score,
                "date": datetime.now().strftime("%b %d, %Y"),
                "timestamp": datetime.now().isoformat(timespec="seconds"),
            },
        )
        del history[25:]
        self._save_users(users)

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
            elif "register" in boxes and _inside(boxes["register"], event.x, event.y):
                self._build_register_page()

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

                    bg_image = ImageOps.fit(source, (max(w, 1), max(h, 1)), method=resample, centering=(0.5, 0.5))
                    bg_image = bg_image.filter(ImageFilter.GaussianBlur(12))
                    bg_overlay = Image.new("RGB", bg_image.size, "#030302")
                    bg_image = Image.blend(bg_image, bg_overlay, 0.62)

                    page_image = source.copy()
                    page_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    offset = ((max(w, 1) - page_image.width) // 2, (max(h, 1) - page_image.height) // 2)
                    bg_image.paste(page_image, offset)

                    self._home_start_photo = ImageTk.PhotoImage(bg_image)
                    canvas.create_image(0, 0, image=self._home_start_photo, anchor="nw")
                except Exception:
                    self._home_start_photo = None
                    canvas.create_text(w / 2, h / 2, text="Glow vth Flow", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")
            else:
                canvas.create_text(w / 2, h / 2, text="Glow vth Flow", font=("Georgia", 42, "bold"), fill="#f1c34e", anchor="center")

            canvas._home_hitboxes = {
                "login": _ref_rect(w, h, (252, 1050, 772, 1155)),
                "register": _ref_rect(w, h, (252, 1185, 772, 1288)),
            }
            canvas.configure(cursor="hand2")

        canvas.bind("<Configure>", _on_resize)

    def _build_admin_page(self):
        self._clear_window()
        page = tk.Frame(self, bg="#050505")
        page.pack(fill="both", expand=True)

        card = tk.Frame(page, bg="#0c0c0c", highlightbackground="#9f7a26", highlightthickness=1, padx=44, pady=36)
        card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.68, relheight=0.48)

        tk.Label(card, text="glow vth flow", bg="#0c0c0c", fg="#f1c34e", font=("Georgia", 24, "bold")).pack(anchor="w")
        tk.Label(card, text="Admin", bg="#0c0c0c", fg="#ffffff", font=("Georgia", 42, "bold")).pack(anchor="w", pady=(18, 6))
        tk.Label(
            card,
            text="Admin panel access can be connected here for managing users, reports, and datasets.",
            bg="#0c0c0c",
            fg="#d8d0c6",
            font=("Segoe UI", 14),
            wraplength=620,
            justify="left",
        ).pack(anchor="w", pady=(0, 24))
        tk.Button(
            card,
            text="Back to Home",
            command=self._build_home_page,
            bg="#d9a63a",
            fg="#111111",
            activebackground="#f1c34e",
            relief="flat",
            padx=24,
            pady=10,
            cursor="hand2",
            font=("Georgia", 13, "bold"),
        ).pack(anchor="w")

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
                messagebox.showinfo("Forgot Password", "Please create a new account or contact the project admin.")

        canvas.bind("<Button-1>", _on_canvas_click)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    from PIL import ImageOps

                    bg_image = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    bg_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    bg_canvas = Image.new("RGB", (max(w, 1), max(h, 1)), "#0b0b0b")
                    bg_offset = ((max(w, 1) - bg_image.width) // 2, (max(h, 1) - bg_image.height) // 2)
                    bg_canvas.paste(bg_image, bg_offset)
                    bg_photo = ImageTk.PhotoImage(bg_canvas)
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
            }

            user_h = max(24, int(user_box[3] - user_box[1]))
            pass_h = max(24, int(pass_box[3] - pass_box[1]))
            font_size = max(10, min(18, int(user_h * 0.55)))
            u_entry.configure(font=("Georgia", font_size), bg=entry_bg)
            p_entry.configure(font=("Georgia", font_size), bg=entry_bg)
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

        canvas.bind("<Button-1>", _on_canvas_click)

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    bg_image = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    bg_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    bg_canvas = Image.new("RGB", (max(w, 1), max(h, 1)), "#0b0b0b")
                    bg_offset = ((max(w, 1) - bg_image.width) // 2, (max(h, 1) - bg_image.height) // 2)
                    bg_canvas.paste(bg_image, bg_offset)
                    bg_photo = ImageTk.PhotoImage(bg_canvas)
                    canvas.bg_photo = bg_photo
                    canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                except Exception:
                    canvas.configure(bg="#0d0d0d")
            else:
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

        if not full_name or not username_key or not password:
            messagebox.showwarning("Missing details", "Please enter full name, username, and password.")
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

    def _login_user(self, username, password):
        username_key = self._normalize_username(username)

        if not username_key or not password:
            messagebox.showwarning("Missing details", "Please enter username and password.")
            return

        users = self._load_users()
        user = users.get(username_key)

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
        ttk.Button(title_row, text="Logout", style="Ghost.TButton", command=self._build_login_page).pack(side="right")

        if show_back:
            ttk.Button(title_row, text="Back", style="Ghost.TButton", command=self._build_dashboard_page).pack(side="right", padx=(0, 10))

        ttk.Label(header, text=subtitle, style="Subtitle.TLabel").pack(anchor="w", pady=(4, 0))

    def _get_display_name(self):
        if not self.current_user:
            return "User"
        return self.current_user.get("full_name") or self.current_user.get("username") or "User"

    def _dashboard_stats(self):
        history = self._analysis_history()
        now = datetime.now()
        monthly_count = 0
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
            "monthly_count": monthly_count,
        }

    def _build_dashboard_page(self):
        self._clear_window()
        self.geometry("1200x800")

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
            if "skin" in boxes and _inside(boxes["skin"], event.x, event.y):
                self._open_skin_form()
            elif "hair" in boxes and _inside(boxes["hair"], event.x, event.y):
                self._open_hair_form()
            elif "history" in boxes and _inside(boxes["history"], event.x, event.y):
                self._show_history_reports()
            elif "profile" in boxes and _inside(boxes["profile"], event.x, event.y):
                self._show_profile_page()
            elif "logout" in boxes and _inside(boxes["logout"], event.x, event.y):
                self._build_login_page()

        canvas.bind("<Button-1>", _on_click)

        def _draw_text(w, h, x, y, **kwargs):
            px, py = _ref_point(w, h, x, y)
            font = kwargs.pop("font")
            size = max(8, int(font[1] * min(w / reference_size[0], h / reference_size[1])))
            canvas.create_text(px, py, font=(font[0], size, *font[2:]), **kwargs)

        def _draw_mask(w, h, rect, fill="#070808"):
            x1, y1, x2, y2 = _ref_rect(w, h, rect)
            canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=fill)

        def _draw_profile_icon(w, h, x, y, gender):
            cx, cy = _ref_point(w, h, x, y)
            scale = min(w / reference_size[0], h / reference_size[1])
            r = max(18, int(30 * scale))
            gender_key = str(gender or "").strip().lower()
            hair_color = "#1d1510" if gender_key.startswith("f") else "#2b2017"
            accent = "#f1c34e" if gender_key.startswith("f") else "#d9a63a"

            canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#15110a", outline="#f1c34e", width=max(1, int(2 * scale)))
            canvas.create_oval(cx - r + 7 * scale, cy - r + 7 * scale, cx + r - 7 * scale, cy + r - 7 * scale, fill="#e5b878", outline="")
            if gender_key.startswith("m"):
                canvas.create_arc(cx - r + 8 * scale, cy - r + 4 * scale, cx + r - 8 * scale, cy + 8 * scale, start=0, extent=180, style="pieslice", fill=hair_color, outline="")
                canvas.create_rectangle(cx - 13 * scale, cy + 9 * scale, cx + 13 * scale, cy + 20 * scale, fill=hair_color, outline="")
                canvas.create_line(cx - 15 * scale, cy + 7 * scale, cx + 15 * scale, cy + 7 * scale, fill=hair_color, width=max(1, int(2 * scale)))
            else:
                canvas.create_arc(cx - r + 4 * scale, cy - r + 2 * scale, cx + r - 4 * scale, cy + r + 14 * scale, start=70, extent=230, style="pieslice", fill=hair_color, outline="")
                canvas.create_arc(cx - r + 13 * scale, cy - r + 6 * scale, cx + r - 5 * scale, cy + r - 2 * scale, start=280, extent=120, style="pieslice", fill=accent, outline="")
                canvas.create_oval(cx - 10 * scale, cy - 12 * scale, cx + 12 * scale, cy + 13 * scale, fill="#e5b878", outline="")
            canvas.create_oval(cx - 7 * scale, cy - 2 * scale, cx - 4 * scale, cy + 1 * scale, fill="#050505", outline="")
            canvas.create_oval(cx + 5 * scale, cy - 2 * scale, cx + 8 * scale, cy + 1 * scale, fill="#050505", outline="")
            canvas.create_arc(cx - 8 * scale, cy + 5 * scale, cx + 8 * scale, cy + 15 * scale, start=200, extent=140, style="arc", outline="#050505", width=max(1, int(2 * scale)))

        def _on_resize(event):
            canvas.delete("all")
            w, h = event.width, event.height
            stats = self._dashboard_stats()
            display_name = self._get_display_name().split()[0]
            profile = self._load_users().get(self._current_username(), {})
            gender = profile.get("gender", "")

            if Image is not None and ImageTk is not None and reference_path.exists():
                try:
                    bg_image = Image.open(reference_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    bg_image.thumbnail((max(w, 1), max(h, 1)), resample)
                    bg_canvas = Image.new("RGB", (max(w, 1), max(h, 1)), "#050505")
                    offset = ((max(w, 1) - bg_image.width) // 2, (max(h, 1) - bg_image.height) // 2)
                    bg_canvas.paste(bg_image, offset)
                    bg_photo = ImageTk.PhotoImage(bg_canvas)
                    canvas.bg_photo = bg_photo
                    canvas.create_image(0, 0, image=bg_photo, anchor="nw")
                except Exception:
                    canvas.configure(bg="#050505")

            # Replace sample user/date/stat text with live user data.
            _draw_mask(w, h, (340, 118, 765, 205), "#070808")
            _draw_mask(w, h, (1195, 18, 1495, 92), "#070808")
            _draw_mask(w, h, (1276, 126, 1460, 185), "#11100d")
            _draw_mask(w, h, (450, 270, 525, 315), "#0b0a0d")
            _draw_mask(w, h, (575, 245, 760, 360), "#0b0a0d")
            _draw_mask(w, h, (1100, 245, 1260, 360), "#080909")
            _draw_mask(w, h, (880, 690, 1435, 970), "#080909")

            greeting_size = 30 if len(display_name) > 10 else 34
            _draw_text(
                w,
                h,
                342,
                130,
                text=f"Welcome back, {display_name}!",
                font=("Georgia", greeting_size, "bold"),
                fill="#f1c34e",
                anchor="nw",
            )
            _draw_text(w, h, 342, 178, text="Here's your skin & hair health overview", font=("Segoe UI", 18), fill="#ffffff", anchor="nw")

            _draw_profile_icon(w, h, 1268, 56, gender)
            _draw_text(w, h, 1325, 40, text=f"Hello, {display_name}!", font=("Georgia", 21, "bold"), fill="#fff2c6", anchor="nw")
            _draw_text(w, h, 1325, 68, text="Premium User", font=("Segoe UI", 14), fill="#f1c34e", anchor="nw")
            _draw_text(w, h, 1292, 150, text=datetime.now().strftime("%b %d, %Y"), font=("Georgia", 18), fill="#fff2c6", anchor="nw")

            _draw_text(w, h, 458, 282, text=f"{stats['overall']}%", font=("Georgia", 28), fill="#ffffff", anchor="center")
            _draw_text(w, h, 580, 248, text="Overall Score", font=("Segoe UI", 18), fill="#ffffff", anchor="nw")
            _draw_text(w, h, 580, 286, text=stats["label"], font=("Georgia", 30, "bold"), fill="#ffffff", anchor="nw")
            _draw_text(w, h, 580, 334, text=stats["note"], font=("Segoe UI", 17), fill="#92e044", anchor="nw")

            _draw_text(w, h, 1110, 248, text="Analyses Done", font=("Segoe UI", 18), fill="#ffffff", anchor="nw")
            _draw_text(w, h, 1110, 286, text=str(stats["monthly_count"]), font=("Georgia", 34), fill="#ffffff", anchor="nw")
            _draw_text(w, h, 1110, 334, text="This Month", font=("Segoe UI", 17), fill="#92e044", anchor="nw")

            _draw_text(w, h, 884, 705, text="Recent Analysis", font=("Georgia", 18, "bold"), fill="#f1c34e", anchor="nw")
            _draw_text(w, h, 1320, 707, text="View All ->", font=("Segoe UI", 14), fill="#f1c34e", anchor="nw")
            recent = stats["history"][:4]
            if not recent:
                _draw_text(w, h, 920, 780, text="No analysis yet. Start with skin or hair analysis.", font=("Segoe UI", 16), fill="#ffffff", anchor="nw")
            else:
                y = 755
                for item in recent:
                    title = "Skin Analysis" if item.get("type") == "skin" else "Hair Analysis"
                    label = str(item.get("label") or "Completed")[:28]
                    color = "#b4dd64" if item.get("type") == "skin" else "#9ed3ff"
                    _draw_text(w, h, 960, y, text=title, font=("Segoe UI", 15), fill="#ffffff", anchor="nw")
                    _draw_text(w, h, 960, y + 24, text=item.get("date", ""), font=("Segoe UI", 12), fill="#d7d0c6", anchor="nw")
                    _draw_text(w, h, 1220, y + 11, text=label, font=("Segoe UI", 12), fill=color, anchor="nw")
                    y += 60

            canvas._dashboard_hitboxes = {
                "skin": _ref_rect(w, h, (560, 590, 760, 635)),
                "hair": _ref_rect(w, h, (1110, 590, 1325, 635)),
                "history": _ref_rect(w, h, (0, 450, 315, 520)),
                "profile": _ref_rect(w, h, (0, 520, 315, 590)),
                "logout": _ref_rect(w, h, (0, 940, 190, 1020)),
            }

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

        page = tk.Frame(self, bg="#050505")
        page.pack(fill="both", expand=True)

        header = tk.Frame(page, bg="#050505", padx=34, pady=24)
        header.pack(fill="x")
        tk.Label(header, text="glow vth flow", bg="#050505", fg="#f1c34e", font=("Georgia", 20, "bold")).pack(side="left")
        tk.Button(
            header,
            text="Back to Dashboard",
            command=self._build_dashboard_page,
            bg="#11100d",
            fg="#f1c34e",
            activebackground="#1a1710",
            activeforeground="#ffffff",
            relief="solid",
            bd=1,
            padx=14,
            pady=7,
            cursor="hand2",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="right")

        shell = tk.Frame(page, bg="#050505", padx=42, pady=12)
        shell.pack(fill="both", expand=True)

        card = tk.Frame(shell, bg="#0c0c0c", highlightbackground="#9f7a26", highlightthickness=1, padx=34, pady=30)
        card.pack(fill="both", expand=True)

        tk.Label(card, text="Profile", bg="#0c0c0c", fg="#ffffff", font=("Georgia", 34, "bold")).pack(anchor="w")
        tk.Label(
            card,
            text="Manage your personal details for your skin and hair care journey.",
            bg="#0c0c0c",
            fg="#d8d0c6",
            font=("Segoe UI", 13),
        ).pack(anchor="w", pady=(4, 24))

        form = tk.Frame(card, bg="#0c0c0c")
        form.pack(fill="x")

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

        entries = []
        for index, (label, key, placeholder) in enumerate(fields):
            has_saved_value = bool(profile_vars[key].get())
            row = index // 2
            col = index % 2
            box = tk.Frame(form, bg="#0c0c0c")
            box.grid(row=row, column=col, sticky="ew", padx=(0, 24) if col == 0 else (0, 0), pady=(0, 18))
            tk.Label(box, text=label, bg="#0c0c0c", fg="#f1c34e", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))
            entry = tk.Entry(
                box,
                textvariable=profile_vars[key],
                bg="#111111",
                fg="#f5f0e8",
                insertbackground="#f4bd4f",
                disabledbackground="#111111",
                disabledforeground="#d8d0c6",
                relief="solid",
                bd=1,
                font=("Georgia", 14),
            )
            entry.pack(fill="x", ipady=11)
            if not has_saved_value:
                profile_vars[key].set(placeholder)
                entry.configure(fg="#8e867c")

                def focus_in(e, ent=entry, var=profile_vars[key], ph=placeholder):
                    if var.get() == ph:
                        var.set("")
                        ent.configure(fg="#f5f0e8")

                def focus_out(e, ent=entry, var=profile_vars[key], ph=placeholder):
                    if not var.get():
                        var.set(ph)
                        ent.configure(fg="#8e867c")

                entry.bind("<FocusIn>", focus_in)
                entry.bind("<FocusOut>", focus_out)
            entries.append((entry, key, placeholder))

        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        for entry, _, _ in entries:
            entry.configure(state="normal" if editing else "disabled")

        actions = tk.Frame(card, bg="#0c0c0c")
        actions.pack(fill="x", pady=(18, 0))

        if editing:
            def clean_and_save():
                for _, key, placeholder in entries:
                    if profile_vars[key].get() == placeholder:
                        profile_vars[key].set("")
                self._save_profile(profile_vars)

            tk.Button(actions, text="Save Profile", command=clean_and_save, bg="#d9a63a", fg="#111111", activebackground="#f1c34e", relief="flat", padx=26, pady=11, cursor="hand2", font=("Georgia", 14, "bold")).pack(side="left")
            tk.Button(actions, text="Cancel", command=lambda: self._show_profile_page(editing=False), bg="#11100d", fg="#f1c34e", activebackground="#1a1710", activeforeground="#ffffff", relief="solid", bd=1, padx=22, pady=10, cursor="hand2", font=("Segoe UI", 11, "bold")).pack(side="left", padx=(14, 0))
        else:
            tk.Button(actions, text="Edit Profile", command=lambda: self._show_profile_page(editing=True), bg="#d9a63a", fg="#111111", activebackground="#f1c34e", relief="flat", padx=26, pady=11, cursor="hand2", font=("Georgia", 14, "bold")).pack(side="left")
            tk.Button(actions, text="Delete Account", command=self._delete_current_account, bg="#1a0909", fg="#ffb4a8", activebackground="#8b1e1e", activeforeground="#ffffff", relief="solid", bd=1, padx=24, pady=10, cursor="hand2", font=("Segoe UI", 11, "bold")).pack(side="right")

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
        canvas._history_delete_hitboxes = {}

        def _inside(rect, x, y):
            x1, y1, x2, y2 = rect
            return x1 <= x <= x2 and y1 <= y <= y2

        def _on_click(event):
            boxes = getattr(canvas, "_history_delete_hitboxes", {})
            for history_index, rect in boxes.items():
                if _inside(rect, event.x, event.y):
                    self._delete_history_report(history_index)
                    return

        canvas.bind("<Button-1>", _on_click)

        def _on_resize(event):
            canvas.delete("all")
            canvas._history_delete_hitboxes = {}
            w, h = event.width, event.height
            canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")
            canvas.create_text(44, 36, text="glow vth flow", font=("Georgia", 22, "bold"), fill="#f1c34e", anchor="nw")
            canvas.create_text(44, 82, text=f"{self._get_display_name()}'s History Reports", font=("Georgia", 34, "bold"), fill="#ffffff", anchor="nw")
            canvas.create_text(44, 128, text="Every completed skin and hair analysis is saved here for this account.", font=("Segoe UI", 15), fill="#d8d0c6", anchor="nw")

            x1, y1, x2 = 44, 190, w - 44
            canvas.create_rectangle(x1, y1, x2, h - 90, fill="#0c0c0c", outline="#9f7a26", width=1)

            if not history:
                canvas.create_text(x1 + 28, y1 + 36, text="No reports yet. Complete a skin or hair analysis to build your history.", font=("Segoe UI", 16), fill="#ffffff", anchor="nw")
                return

            y = y1 + 28
            for index, item in enumerate(history[:12], start=1):
                title = "Skin Analysis" if item.get("type") == "skin" else "Hair Analysis"
                label = item.get("label", "Completed")
                date = item.get("date", "")
                canvas.create_text(x1 + 28, y, text=f"{index:02d}", font=("Georgia", 18, "bold"), fill="#f1c34e", anchor="nw")
                canvas.create_text(x1 + 82, y, text=title, font=("Segoe UI", 17, "bold"), fill="#ffffff", anchor="nw")
                canvas.create_text(x1 + 82, y + 26, text=date, font=("Segoe UI", 12), fill="#cfc6ba", anchor="nw")
                canvas.create_text(x1 + 330, y, text=label, font=("Segoe UI", 15), fill="#f1c34e", anchor="nw")
                delete_box = (x2 - 58, y - 2, x2 - 24, y + 34)
                canvas._history_delete_hitboxes[index - 1] = delete_box
                bx1, by1, bx2, by2 = delete_box
                canvas.create_rectangle(bx1, by1, bx2, by2, fill="#11100d", outline="#9f7a26", width=1)
                canvas.create_line(bx1 + 10, by1 + 10, bx2 - 10, by2 - 10, fill="#f1c34e", width=2)
                canvas.create_line(bx2 - 10, by1 + 10, bx1 + 10, by2 - 10, fill="#f1c34e", width=2)
                canvas.create_line(x1 + 24, y + 56, x2 - 24, y + 56, fill="#2d2617")
                y += 66

        canvas.bind("<Configure>", _on_resize)
        ttk.Button(self, text="Back to Dashboard", style="Ghost.TButton", command=self._build_dashboard_page).place(relx=0.97, rely=0.04, anchor="ne")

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

        page = tk.Canvas(self, bg="#050505", highlightthickness=0)
        page.pack(fill="both", expand=True)
        result_bg_path = UI_ASSET_DIR / "home_start_page.png"

        def _paint_result_background(event=None):
            w = max(1, page.winfo_width())
            h = max(1, page.winfo_height())
            page.delete("result_bg")
            if Image is not None and ImageTk is not None and result_bg_path.exists():
                try:
                    from PIL import ImageFilter, ImageOps

                    source = Image.open(result_bg_path).convert("RGB")
                    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                    bg_image = ImageOps.fit(source, (w, h), method=resample, centering=(0.5, 0.5))
                    bg_image = bg_image.filter(ImageFilter.GaussianBlur(5))
                    dark_layer = Image.new("RGB", (w, h), "#030302")
                    bg_image = Image.blend(bg_image, dark_layer, 0.5)
                    self._result_bg_photo = ImageTk.PhotoImage(bg_image)
                    page.create_image(0, 0, image=self._result_bg_photo, anchor="nw", tags="result_bg")
                except Exception:
                    page.create_rectangle(0, 0, w, h, fill="#050505", outline="", tags="result_bg")
            else:
                page.create_rectangle(0, 0, w, h, fill="#050505", outline="", tags="result_bg")

            page.create_rectangle(0, 0, w, h, fill="#000000", stipple="gray25", outline="", tags="result_bg")
            page.create_line(34, 104, w - 34, 104, fill="#9f7a26", width=1, tags="result_bg")
            page.create_line(34, h - 34, w - 34, h - 34, fill="#9f7a26", width=1, tags="result_bg")
            page.tag_lower("result_bg")

        page.bind("<Configure>", _paint_result_background)

        header = tk.Frame(page, bg="#080705", height=82)
        header.place(relx=0, rely=0, relwidth=1, height=82)
        header.pack_propagate(False)

        tk.Label(
            header,
            text="Glow vth Flow",
            bg="#080705",
            fg="#f6cf72",
            font=("Georgia", 22, "bold"),
        ).pack(side="left", padx=(34, 10), pady=22)
        tk.Label(
            header,
            text="Recommendation System",
            bg="#080705",
            fg="#d9c698",
            font=("Segoe UI", 11),
        ).pack(side="left", pady=28)

        tk.Button(
            header,
            text="Back to Dashboard",
            command=self._build_dashboard_page,
            bg="#12100b",
            fg="#f6cf72",
            activebackground="#d9a63a",
            activeforeground="#050505",
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground="#9f7a26",
            cursor="hand2",
            padx=18,
            pady=8,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="right", padx=34, pady=18)

        body = tk.Frame(page, bg="#050505", highlightbackground="#9f7a26", highlightthickness=1)
        body.place(relx=0.5, rely=0.55, anchor="center", relwidth=0.88, relheight=0.78)

        content = tk.Frame(body, bg="#050505")
        content.pack(fill="both", expand=True, padx=28, pady=26)

        title_card = tk.Frame(content, bg="#0c0a07", highlightbackground="#9f7a26", highlightthickness=1)
        title_card.pack(fill="x")
        title_card.grid_columnconfigure(0, weight=1)

        tk.Label(
            title_card,
            text=title,
            bg="#0c0a07",
            fg="#f6cf72",
            font=("Georgia", 32, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=28, pady=(24, 4))
        tk.Label(
            title_card,
            text="Natural care insights with personalized Ayurveda-inspired remedies",
            bg="#0c0a07",
            fg="#d9c698",
            font=("Segoe UI", 13),
        ).grid(row=1, column=0, sticky="w", padx=30, pady=(0, 24))

        result_shell = tk.Frame(content, bg="#050505", highlightbackground="#2d2412", highlightthickness=1)
        result_shell.pack(fill="both", expand=True, pady=(24, 0))

        result_header = tk.Frame(result_shell, bg="#100e0a")
        result_header.pack(fill="x")
        tk.Label(
            result_header,
            text="Personalized Recommendations",
            bg="#100e0a",
            fg="#f6cf72",
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left", padx=22, pady=14)
        text_wrap = tk.Frame(result_shell, bg="#090806")
        text_wrap.pack(fill="both", expand=True, padx=18, pady=18)
        text_wrap.grid_rowconfigure(0, weight=1)
        text_wrap.grid_columnconfigure(0, weight=1)

        result_text = tk.Text(
            text_wrap,
            bg="#090806",
            fg="#f7ead0",
            insertbackground="#f6cf72",
            selectbackground="#73561b",
            selectforeground="#ffffff",
            font=("Georgia", 14),
            wrap="word",
            relief="flat",
            padx=22,
            pady=20,
            spacing1=4,
            spacing2=3,
            spacing3=12,
        )
        scrollbar = ttk.Scrollbar(text_wrap, orient="vertical", command=result_text.yview)
        result_text.configure(yscrollcommand=scrollbar.set)
        result_text.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        result_text.insert("1.0", msg)
        result_text.configure(state="disabled")


    def _open_hair_form(self):
        questions = [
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
            {"field": "age_group", "label": "What is your age group?", "options": SKIN_OPTIONS["age_group"]},
            {"field": "skin_type", "label": "What is your skin type?", "options": SKIN_OPTIONS["skin_type"]},
            {"field": "main_concerns", "label": "Select your main skin concern(s).", "options": SKIN_CONCERNS, "multi": True},
            {"field": "past_treatments", "label": "Any past medical treatments?", "options": SKIN_OPTIONS["past_treatments"]},
            {"field": "sun_exposure", "label": "What is your typical sun exposure level?", "options": SKIN_OPTIONS["sun_exposure"]},
            {"field": "water_intake", "label": "How is your daily water intake?", "options": SKIN_OPTIONS["water_intake"]},
            {"field": "food_habit", "label": "How is your food habit or diet?", "options": SKIN_OPTIONS["food_habit"]},
            {"field": "image", "label": "Would you like to upload a skin image?", "options": ["Upload Skin Image", "Skip"]},
            {"field": "allergic_ingredients", "label": "Any ingredients you are allergic to?", "text": True, "placeholder": "Example: Lemon, Honey or None"},
        ]
        self._build_analysis_chat("skin", questions)

    def _build_analysis_chat(self, kind, questions):
        self._clear_window()
        self.geometry("1200x800")

        canvas = tk.Canvas(self, highlightthickness=0, bg="#050505")
        canvas.pack(fill="both", expand=True)
        reference_path = UI_ASSET_DIR / "analysis_chat_reference.png"
        reference_size = (1536, 1024)
        answers = {}
        selections = set()
        state = {"index": 0, "hitboxes": {}, "entry": None}

        def _scale(w, h):
            src_w, src_h = reference_size
            scale = min(w / src_w, h / src_h)
            return scale, (w - src_w * scale) / 2, (h - src_h * scale) / 2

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
            state["index"] += 1
            selections.clear()
            if state["index"] >= len(questions):
                self._submit_analysis_answers(kind, answers)
                return
            _render()

        def _handle_click(event):
            for key, rect in state.get("hitboxes", {}).items():
                if not _inside(rect, event.x, event.y):
                    continue
                if key == "dashboard":
                    self._build_dashboard_page()
                    return
                if key == "logout":
                    self._build_login_page()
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

        def _draw_bg(w, h):
            if Image is None or ImageTk is None or not reference_path.exists():
                canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")
                return
            try:
                bg_image = Image.open(reference_path).convert("RGB")
                resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
                bg_image.thumbnail((max(w, 1), max(h, 1)), resample)
                bg_canvas = Image.new("RGB", (max(w, 1), max(h, 1)), "#050505")
                offset = ((max(w, 1) - bg_image.width) // 2, (max(h, 1) - bg_image.height) // 2)
                bg_canvas.paste(bg_image, offset)
                photo = ImageTk.PhotoImage(bg_canvas)
                canvas.bg_photo = photo
                canvas.create_image(0, 0, image=photo, anchor="nw")
            except Exception:
                canvas.create_rectangle(0, 0, w, h, fill="#050505", outline="")

        def _draw_text(w, h, x, y, text, size=16, family="Segoe UI", fill="#ffffff", anchor="nw", weight=None):
            extra = (weight,) if weight else ()
            canvas.create_text(*_pt(w, h, x, y), text=text, fill=fill, anchor=anchor, font=_font(w, h, family, size, *extra), justify="left")

        def _draw_round_rect(x1, y1, x2, y2, radius, **kwargs):
            points = [
                x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
                x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
                x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
            ]
            return canvas.create_polygon(points, smooth=True, **kwargs)

        def _render(event=None):
            _clean_entry()
            canvas.delete("all")
            w = canvas.winfo_width() or 1200
            h = canvas.winfo_height() or 800
            _draw_bg(w, h)
            state["hitboxes"] = {}

            title = "Skin Analysis Chatbot" if kind == "skin" else "Hair Analysis Chatbot"
            subtitle = "Let's understand your skin better" if kind == "skin" else "Let's understand your hair better"
            q = questions[state["index"]]
            step = state["index"] + 1
            total = len(questions)
            percent = int((step - 1) / total * 100)

            # Dynamic masks over the reference sample text.
            for r in [(350, 25, 1130, 120), (350, 145, 1120, 190), (450, 205, 1020, 360), (350, 380, 1225, 900), (1280, 25, 1490, 90), (1240, 105, 1445, 165)]:
                canvas.create_rectangle(*_rect(w, h, r), fill="#050505", outline="#050505")

            _draw_text(w, h, 355, 38, title, size=34, family="Georgia", weight="bold")
            _draw_text(w, h, 355, 94, subtitle, size=18, fill="#f1c34e")
            _draw_text(w, h, 355, 164, f"Step {step} of {total}", size=14, fill="#fff2c6")
            _draw_text(w, h, 975, 164, f"{percent}% Completed", size=14, fill="#fff2c6")
            px1, py1, px2, py2 = _rect(w, h, (485, 166, 960, 178))
            _draw_round_rect(px1, py1, px2, py2, 8, fill="#211d12", outline="#3f3315")
            fill_x = px1 + (px2 - px1) * max(0.04, (step - 1) / total)
            _draw_round_rect(px1, py1, fill_x, py2, 8, fill="#f1c34e", outline="#f1c34e")

            display_name = self._get_display_name().split()[0]
            _draw_text(w, h, 1260, 32, f"Hello, {display_name}!", size=19, family="Georgia", weight="bold")
            _draw_text(w, h, 1260, 65, "Premium User", size=13, fill="#f1c34e")
            _draw_text(w, h, 1265, 128, datetime.now().strftime("%b %d, %Y"), size=17, family="Georgia", fill="#fff2c6")

            _draw_text(w, h, 475, 228, f"Hi! I'm your {title.replace(' Chatbot', '')} Assistant.", size=18)
            _draw_text(w, h, 475, 266, "I'll ask one question at a time and prepare your final result.", size=16)
            _draw_text(w, h, 475, 312, "Choose the best answer below.", size=16, fill="#fff2c6")

            card = _rect(w, h, (350, 385, 1225, 875))
            _draw_round_rect(*card, 22, fill="#070707", outline="#7b5d21")
            _draw_text(w, h, 375, 410, f"{step}. {q['label']}", size=23, family="Georgia", weight="bold")

            if q.get("text"):
                ex1, ey1, ex2, ey2 = _rect(w, h, (385, 510, 1105, 565))
                _draw_round_rect(ex1, ey1, ex2, ey2, 14, fill="#101010", outline="#6f551e")
                entry = tk.Entry(self, bg="#101010", fg="#f5f0e8", insertbackground="#f1c34e", relief="flat", font=("Georgia", max(11, int(16 * _scale(w, h)[0]))))
                entry.insert(0, q.get("placeholder", "Type your answer"))
                state["entry"] = entry
                canvas.create_window(ex1 + 18, (ey1 + ey2) / 2, window=entry, width=max(180, ex2 - ex1 - 36), height=max(28, ey2 - ey1 - 12), anchor="w")
                sx1, sy1, sx2, sy2 = _rect(w, h, (1125, 510, 1200, 565))
                _draw_round_rect(sx1, sy1, sx2, sy2, 18, fill="#b88620", outline="#f1c34e")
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
                    selected = option in selections
                    fill = "#181206" if selected else "#0d0d0d"
                    outline = "#f1c34e" if selected else "#3f3729"
                    _draw_round_rect(rx1, ry1, rx2, ry2, 16, fill=fill, outline=outline)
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
                    nx1, ny1, nx2, ny2 = _rect(w, h, (980, 800, 1190, 850))
                    _draw_round_rect(nx1, ny1, nx2, ny2, 18, fill="#b88620", outline="#f1c34e")
                    _draw_text(w, h, 1085, 815, "Next", size=16, anchor="center", weight="bold")
                    state["hitboxes"]["next_multi"] = (nx1, ny1, nx2, ny2)

            state["hitboxes"]["dashboard"] = _rect(w, h, (0, 315, 300, 370))
            state["hitboxes"]["logout"] = _rect(w, h, (20, 670, 205, 730))

        canvas.bind("<Configure>", _render)
        canvas.after(50, _render)

    def _submit_analysis_answers(self, kind, answers):
        if kind == "hair":
            response = self._post_to_backend("/predict_hair", data=answers)
            if not response:
                self._build_dashboard_page()
                return
            msg = "Analysis Complete:\n\n" + self._format_recommendations(response.get("recommendations", []))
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
                    f"Recommendation {index}  |  Remedy #{item['remedy_code']}",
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
