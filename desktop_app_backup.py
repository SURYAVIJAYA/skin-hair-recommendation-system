import tkinter as tk
import hashlib
import json
import os
import secrets
import threading
import time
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
    "bg": "#f4f7f5",
    "surface": "#ffffff",
    "surface_alt": "#edf4f1",
    "ink": "#18251f",
    "muted": "#63726b",
    "line": "#d9e3de",
    "primary": "#1f6f5b",
    "primary_dark": "#155243",
    "accent": "#d9895b",
    "hair": "#795548",
    "skin": "#b66a57",
    "result_bg": "#fbfcfb",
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


class RecommendationDesktopApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Skin and Hair Recommendation System")
        self.geometry("1040x720")
        self.minsize(920, 620)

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
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 10), foreground="#ffffff", background=COLORS["primary"])
        style.map("Primary.TButton", background=[("active", COLORS["primary_dark"])], foreground=[("active", "#ffffff")])
        style.configure("Ghost.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8), foreground=COLORS["primary"], background=COLORS["surface"])
        style.configure("TCombobox", padding=(8, 6))
        style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=(18, 10))
        style.configure("TEntry", padding=(8, 6))

    def _reset_images(self):
        self._image_refs = []

    def _load_photo(self, image_path, size):
        if Image is None or ImageTk is None or not image_path or not Path(image_path).exists():
            return None

        try:
            image = Image.open(image_path).convert("RGB")
            image.thumbnail(size)
            canvas = Image.new("RGB", size, COLORS["surface_alt"])
            offset = ((size[0] - image.width) // 2, (size[1] - image.height) // 2)
            canvas.paste(image, offset)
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

    def _build_home_page(self):
        self._clear_window()
        self.current_user = None

        nav = ttk.Frame(self, padding=(30, 20, 30, 20), style="Panel.TFrame")
        nav.pack(fill="x", side="top")
        
        ttk.Label(nav, text="glow vth flow", font=("Segoe UI", 16, "bold"), background=COLORS["surface"], foreground=COLORS["primary_dark"]).pack(side="left")
        
        ttk.Button(nav, text="New Login", style="Ghost.TButton", command=self._build_register_page).pack(side="right", padx=(10, 0))
        ttk.Button(nav, text="Login", style="Primary.TButton", command=self._build_login_page).pack(side="right")
        
        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill="both", expand=True)
        
        logo_path = UI_ASSET_DIR / "glow_vth_flow_logo.png"
        photo = self._load_photo(logo_path, (600, 600))
        
        if photo:
            tk.Label(body, image=photo, bg=COLORS["bg"]).pack(expand=True)
        else:
            tk.Label(body, text="glow vth flow", bg=COLORS["bg"], fg=COLORS["primary_dark"], font=("Segoe UI", 48, "bold")).pack(expand=True)

    def _build_login_page(self):
        self._clear_window()
        self.current_user = None
        card = self._build_auth_card("Login", "Welcome back. Sign in to open your recommendation forms.")

        username = self._build_auth_entry(card, "Username")
        password = self._build_auth_entry(card, "Password", show="*")

        ttk.Button(
            card,
            text="Login",
            style="Primary.TButton",
            command=lambda: self._login_user(username.get(), password.get()),
        ).pack(fill="x", pady=(18, 0))
        ttk.Button(
            card,
            text="Create new account",
            command=self._build_register_page,
        ).pack(fill="x", pady=(10, 0))
        ttk.Button(
            card,
            text="Back to Home",
            command=self._build_home_page,
        ).pack(fill="x", pady=(10, 0))

    def _build_register_page(self):
        self._clear_window()
        card = self._build_auth_card("Register", "Create a user account for this desktop system.")

        full_name = self._build_auth_entry(card, "Full name")
        username = self._build_auth_entry(card, "Username")
        password = self._build_auth_entry(card, "Password", show="*")
        confirm_password = self._build_auth_entry(card, "Confirm password", show="*")

        ttk.Button(
            card,
            text="Register",
            style="Primary.TButton",
            command=lambda: self._register_user(
                full_name.get(),
                username.get(),
                password.get(),
                confirm_password.get(),
            ),
        ).pack(fill="x", pady=(18, 0))
        ttk.Button(
            card,
            text="Back to login",
            command=self._build_login_page,
        ).pack(fill="x", pady=(10, 0))
        ttk.Button(
            card,
            text="Back to Home",
            command=self._build_home_page,
        ).pack(fill="x", pady=(10, 0))

    def _build_auth_card(self, title, subtitle):
        shell = tk.Frame(self)
        shell.pack(fill="both", expand=True)

        bg_path = UI_ASSET_DIR / "bg.png"
        photo = self._load_photo(bg_path, (1920, 1080))
        
        if photo:
            bg_label = tk.Label(shell, image=photo, bg=COLORS["bg"])
            bg_label.place(x=0, y=0, relwidth=1, relheight=1)
        else:
            shell.configure(bg=COLORS["bg"])

        # Match the center color of bg.png to make the box "disappear"
        form_bg = "#d0dadc"

        card = tk.Frame(shell, bg=form_bg, padx=40, pady=40)
        card.place(relx=0.5, rely=0.5, anchor="center", width=450)

        tk.Label(card, text="glow vth flow", font=("Segoe UI", 24, "bold"), bg=form_bg, fg=COLORS["ink"], justify="center").pack(pady=(0, 5))
        tk.Label(
            card,
            text="Skin and Hair Care System",
            font=("Segoe UI", 10, "bold"),
            bg=form_bg,
            fg=COLORS["muted"],
            justify="center"
        ).pack(pady=(0, 20))

        tk.Label(card, text=title, font=("Segoe UI", 16, "bold"), bg=form_bg, fg=COLORS["ink"]).pack(anchor="w", pady=(0, 8))
        tk.Label(card, text=subtitle, font=("Segoe UI", 10), bg=form_bg, fg=COLORS["ink"], wraplength=350, justify="left").pack(anchor="w", pady=(0, 20))

        return card

    @staticmethod
    def _build_auth_entry(parent, label, show=None):
        form_bg = "#d0dadc"
        tk.Label(parent, text=label, font=("Segoe UI", 10, "bold"), bg=form_bg, fg=COLORS["ink"]).pack(anchor="w", pady=(10, 3))
        entry = ttk.Entry(parent, show=show)
        entry.pack(fill="x")
        return entry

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
                users = json.load(users_file)
        except (OSError, json.JSONDecodeError):
            messagebox.showerror("User file error", "Could not read saved users. Please check users.json.")
            return {}

        return users if isinstance(users, dict) else {}

    @staticmethod
    def _save_users(users):
        with USERS_PATH.open("w", encoding="utf-8") as users_file:
            json.dump(users, users_file, indent=2)

    def _register_user(self, full_name, username, password, confirm_password):
        full_name = str(full_name or "").strip()
        username_key = self._normalize_username(username)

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
            "salt": salt,
            "password_hash": self._hash_password(password, salt),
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
        self._build_selection_page()

    def _build_page_header(self, subtitle, show_back=False):
        header = ttk.Frame(self, padding=(30, 22, 30, 8))
        header.pack(fill="x")

        title_row = ttk.Frame(header)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="Skin and Hair Care Advisor", style="Title.TLabel").pack(side="left", anchor="w")
        ttk.Button(title_row, text="Logout", style="Ghost.TButton", command=self._build_login_page).pack(side="right")

        if show_back:
            ttk.Button(title_row, text="Back", style="Ghost.TButton", command=self._build_selection_page).pack(side="right", padx=(0, 10))

        ttk.Label(header, text=subtitle, style="Subtitle.TLabel").pack(anchor="w", pady=(4, 0))

    def _get_display_name(self):
        if not self.current_user:
            return "User"
        return self.current_user.get("full_name") or self.current_user.get("username") or "User"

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
        
        canvas = tk.Canvas(self, highlightthickness=0, bg=COLORS["bg"])
        canvas.pack(fill="both", expand=True)
        
        bg_path = UI_ASSET_DIR / "results_bg.png"
        photo = self._load_photo(bg_path, (1920, 1080))
        canvas.image = photo
        
        def _on_resize(event):
            canvas.delete("all")
            if photo:
                canvas.create_image(event.width / 2, event.height / 2, image=photo, anchor="center")
            
            # Title
            canvas.create_text(
                event.width / 2, event.height / 2 - 240, 
                text=title, font=("Segoe UI", 24, "bold", "italic"), fill="#4a3b32", anchor="center"
            )
            
            # Body
            canvas.create_text(
                event.width / 2, event.height / 2 + 50, 
                text=msg, font=("Georgia", 14), fill="#4a3b32", anchor="center", justify="center"
            )

        canvas.bind("<Configure>", _on_resize)
        
        btn = ttk.Button(self, text="Back to Home", style="Ghost.TButton", command=self._build_selection_page)
        btn.place(relx=0.95, rely=0.05, anchor="ne")

    def _open_hair_form(self):
        self._clear_window()
        
        bg_frame = tk.Frame(self)
        bg_frame.pack(fill="both", expand=True)
        bg_path = UI_ASSET_DIR / "hair_bg.png"
        photo = self._load_photo(bg_path, (1920, 1080))
        if photo:
            tk.Label(bg_frame, image=photo, bg=COLORS["bg"]).place(x=0, y=0, relwidth=1, relheight=1)
        else:
            bg_frame.configure(bg=COLORS["bg"])

        page = tk.Frame(bg_frame, bg="white")
        page.place(relx=0.75, rely=0.5, anchor="center", relwidth=0.45, relheight=0.85)

        top_row = tk.Frame(page, bg="white")
        top_row.pack(fill="x", padx=20, pady=(20, 10))
        ttk.Label(top_row, text="Hair Care Chat", style="Title.TLabel", background="white").pack(side="left")
        ttk.Button(top_row, text="Back", style="Ghost.TButton", command=self._build_selection_page).pack(side="right")

        questions = [
            {"field": "main_concerns", "label": "What are your main hair concerns?", "options": HAIR_OPTIONS["main_concern"], "multi": True},
            {"field": "age_group", "label": "What is your age group?", "options": HAIR_OPTIONS["age_group"]},
            {"field": "natural_hair_type", "label": "What is your natural hair type?", "options": HAIR_OPTIONS["natural_hair_type"]},
            {"field": "wash_frequency", "label": "How often do you wash your hair?", "options": HAIR_OPTIONS["wash_frequency"]},
            {"field": "oil_usage", "label": "How frequently do you use oil?", "options": HAIR_OPTIONS["oil_usage"]},
            {"field": "previous_treatment", "label": "Have you had any previous treatments?", "options": HAIR_OPTIONS["previous_treatment"]},
        ]
        
        self.chat_ui = CareChatbot(page, "Hair Profile Conversation", questions, self._recommend_hair_from_chat, self)
        self.chat_ui.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def _recommend_hair_from_chat(self, answers):
        response = self._post_to_backend("/predict_hair", data=answers)
        if not response:
            self.chat_ui._append_message("Bot", "Sorry, I couldn't generate a recommendation.")
            return
        
        msg = self._format_recommendations(response.get("recommendations", []))
        self.chat_ui._append_message("Bot", "Recommendations generated! Opening results...")
        self.after(1000, lambda: self._show_results_page("Recommended Hair Remedies", msg))

    def _open_skin_form(self):
        self._clear_window()
        
        bg_frame = tk.Frame(self)
        bg_frame.pack(fill="both", expand=True)
        bg_path = UI_ASSET_DIR / "skin_bg.png"
        photo = self._load_photo(bg_path, (1920, 1080))
        if photo:
            tk.Label(bg_frame, image=photo, bg=COLORS["bg"]).place(x=0, y=0, relwidth=1, relheight=1)
        else:
            bg_frame.configure(bg=COLORS["bg"])

        page = tk.Frame(bg_frame, bg="white")
        page.place(relx=0.75, rely=0.5, anchor="center", relwidth=0.45, relheight=0.85)

        top_row = tk.Frame(page, bg="white")
        top_row.pack(fill="x", padx=20, pady=(20, 10))
        ttk.Label(top_row, text="Skin Care Chat", style="Title.TLabel", background="white").pack(side="left")
        ttk.Button(top_row, text="Back", style="Ghost.TButton", command=self._build_selection_page).pack(side="right")

        questions = [
            {"field": "main_concerns", "label": "Please select one or multiple main skin concerns:", "options": SKIN_CONCERNS, "multi": True},
            {"field": "skin_type", "label": "What is your skin type?", "options": SKIN_OPTIONS["skin_type"]},
            {"field": "age_group", "label": "What is your age group?", "options": SKIN_OPTIONS["age_group"]},
            {"field": "past_treatments", "label": "Any past medical treatments?", "options": SKIN_OPTIONS["past_treatments"]},
            {"field": "sun_exposure", "label": "What is your typical sun exposure level?", "options": SKIN_OPTIONS["sun_exposure"]},
            {"field": "water_intake", "label": "How is your daily water intake?", "options": SKIN_OPTIONS["water_intake"]},
            {"field": "food_habit", "label": "How is your food habit/diet?", "options": SKIN_OPTIONS["food_habit"]},
            {"field": "allergic_ingredients", "label": "Any ingredients you are allergic to? (e.g. Lemon, Honey or None)", "options": []},
            {"field": "image", "label": "Would you like to upload a skin image to help detect concerns (Optional)?", "options": []},
        ]
        
        self.chat_ui = CareChatbot(page, "Skin Profile Conversation", questions, self._recommend_skin_from_chat, self)
        self.chat_ui.pack(fill="both", expand=True, padx=20, pady=(0, 20))

    def _recommend_skin_from_chat(self, answers):
        files = None
        if "image" in answers and answers["image"] != "skip":
            try:
                files = {"image": open(answers["image"], "rb")}
            except OSError as exc:
                messagebox.showerror("Image error", f"Could not open selected image.\n\nDetails: {exc}")
                return
                
        response = self._post_to_backend("/predict_skin", data=answers, files=files)
        
        if files:
            files["image"].close()
            
        if not response:
            self.chat_ui._append_message("Bot", "Sorry, I couldn't generate a recommendation.")
            return

        detected_concern = response.get("detected_concern")
        msg = f"Analysis Complete:\nImage Status: {response.get('image_status', 'No image status returned.')}\n"
        if detected_concern:
            msg += f"Detected concern: {detected_concern} ({response.get('image_confidence', 0)}% confidence)\n"
            
        msg += "\n" + self._format_recommendations(response.get("recommendations", []))
        self.chat_ui._append_message("Bot", "Recommendations generated! Opening results...")
        self.after(1000, lambda: self._show_results_page("Recommended Skin Remedies", msg))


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
            lines.extend(
                [
                    f"Recommendation {index}  |  Remedy #{item['remedy_code']}",
                    f"Concern: {item.get('main_concern', 'Selected profile')}",
                    f"Ingredients: {item['ingredients']}",
                    f"How to use: {item['remedy']}",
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
