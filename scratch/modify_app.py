
import re

with open('desktop_app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. New Methods (Forgot Password)
new_methods = '''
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
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'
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
'''

# 2. Complete _register_user Method
register_replacement = '''    def _register_user(self, full_name, username, password, confirm_password, email="", phone="", date_of_birth="", gender=""):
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
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'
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
            messagebox.showerror("Register failed", f"Could not save account.\\n\\nDetails: {exc}")
            return

        messagebox.showinfo("Registered", "Account created successfully. Please login.")
        self._build_login_page()
'''

# 3. Apply changes
register_block_pattern = r'    def _register_user\(self, full_name, username, password, confirm_password, email="", phone="", date_of_birth="", gender=""\):.*?    def _login_user'
replacement_block = register_replacement + '\\n' + new_methods + '\\n    def _login_user'

content = re.sub(register_block_pattern, replacement_block, content, flags=re.DOTALL)

with open('desktop_app.py', 'w', encoding='utf-8') as f:
    f.write(content)
