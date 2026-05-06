import re

with open("desktop_app.py", "r", encoding="utf-8") as f:
    content = f.read()

# Make sure SKIN_OPTIONS matches the target before regex replacing
# The user wants sun_exposure, water_intake, food_habit back
skin_options_pattern = re.compile(r'SKIN_OPTIONS = \{.*?\}', re.DOTALL)
skin_options_new = """SKIN_OPTIONS = {
    "skin_type": ["Oily", "Dry", "Normal", "Combination", "Sensitive"],
    "age_group": ["All ages", "Below 18", "18-25", "26-35", "36-50", "Above 50"],
    "past_treatments": ["No", "Creams / Ointments", "Clinical Treatments", "Oral Medications"],
    "sun_exposure": ["Low", "Medium", "High"],
    "water_intake": ["Low", "Medium", "High"],
    "food_habit": ["Spicy", "Dairy", "Junk", "Balanced Diet"],
}"""
content = skin_options_pattern.sub(skin_options_new, content)

chatbot_code = """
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
        self.chat_area.insert("end", f"{text}\\n\\n", "msg")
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

class RecommendationDesktopApp"""

content = content.replace("class RecommendationDesktopApp", chatbot_code)

hair_form_code = """
    def _open_hair_form(self):
        self._clear_window()
        self._build_page_header("Hair Recommendation Chat", show_back=True)
        page = ttk.Frame(self, padding=28)
        page.pack(fill="both", expand=True)

        questions = [
            {"field": "main_concern", "label": "What is your main hair concern?", "options": HAIR_OPTIONS["main_concern"]},
            {"field": "age_group", "label": "What is your age group?", "options": HAIR_OPTIONS["age_group"]},
            {"field": "natural_hair_type", "label": "What is your natural hair type?", "options": HAIR_OPTIONS["natural_hair_type"]},
            {"field": "wash_frequency", "label": "How often do you wash your hair?", "options": HAIR_OPTIONS["wash_frequency"]},
            {"field": "oil_usage", "label": "How frequently do you use oil?", "options": HAIR_OPTIONS["oil_usage"]},
            {"field": "previous_treatment", "label": "Have you had any previous treatments?", "options": HAIR_OPTIONS["previous_treatment"]},
        ]
        
        self.chat_ui = CareChatbot(page, "Hair Profile Conversation", questions, self._recommend_hair_from_chat, self)
        self.chat_ui.pack(side="left", fill="both", expand=True, padx=(0, 12))
        
        results = ttk.Frame(page, style="Panel.TFrame", padding=18)
        results.pack(side="right", fill="both", expand=True, padx=(12, 0))
        self.hair_result_text = self._build_result_box(results, "Recommended Hair Remedies")

    def _recommend_hair_from_chat(self, answers):
        response = self._post_to_backend("/predict_hair", data=answers)
        if not response:
            return
        self._set_result(self.hair_result_text, self._format_recommendations(response.get("recommendations", [])))
"""

skin_form_code = """
    def _open_skin_form(self):
        self._clear_window()
        self._build_page_header("Skin Recommendation Chat", show_back=True)
        page = ttk.Frame(self, padding=28)
        page.pack(fill="both", expand=True)

        questions = [
            {"field": "image", "label": "Would you like to upload a skin image to help detect concerns (Optional)?", "options": []},
            {"field": "main_concerns", "label": "Please select one or multiple main skin concerns:", "options": SKIN_CONCERNS, "multi": True},
            {"field": "skin_type", "label": "What is your skin type?", "options": SKIN_OPTIONS["skin_type"]},
            {"field": "age_group", "label": "What is your age group?", "options": SKIN_OPTIONS["age_group"]},
            {"field": "past_treatments", "label": "Any past medical treatments?", "options": SKIN_OPTIONS["past_treatments"]},
            {"field": "sun_exposure", "label": "What is your typical sun exposure level?", "options": SKIN_OPTIONS["sun_exposure"]},
            {"field": "water_intake", "label": "How is your daily water intake?", "options": SKIN_OPTIONS["water_intake"]},
            {"field": "food_habit", "label": "How is your food habit/diet?", "options": SKIN_OPTIONS["food_habit"]},
            {"field": "allergic_ingredients", "label": "Any ingredients you are allergic to? (e.g. Lemon, Honey or None)", "options": []},
        ]
        
        self.chat_ui = CareChatbot(page, "Skin Profile Conversation", questions, self._recommend_skin_from_chat, self)
        self.chat_ui.pack(side="left", fill="both", expand=True, padx=(0, 12))
        
        results = ttk.Frame(page, style="Panel.TFrame", padding=18)
        results.pack(side="right", fill="both", expand=True, padx=(12, 0))
        self.skin_result_text = self._build_result_box(results, "Recommended Skin Remedies")

    def _recommend_skin_from_chat(self, answers):
        files = None
        if "image" in answers and answers["image"] != "skip":
            try:
                files = {"image": open(answers["image"], "rb")}
            except OSError as exc:
                messagebox.showerror("Image error", f"Could not open selected image.\\n\\nDetails: {exc}")
                return
                
        response = self._post_to_backend("/predict_skin", data=answers, files=files)
        
        if files:
            files["image"].close()
            
        if not response:
            return

        detected_concern = response.get("detected_concern")
        msg = f"Analysis Complete:\\nImage Status: {response.get('image_status', 'No image status returned.')}\\n"
        if detected_concern:
            msg += f"Detected concern: {detected_concern} ({response.get('image_confidence', 0)}% confidence)\\n"
            
        msg += "\\n" + self._format_recommendations(response.get("recommendations", []))
        self._set_result(self.skin_result_text, msg)

"""

pattern = re.compile(r"    def _open_hair_form\(self\):.*?    def _post_to_backend", re.DOTALL)

replacement = hair_form_code + "\n" + skin_form_code + "\n    def _post_to_backend"
content = pattern.sub(replacement, content)

with open("desktop_app.py", "w", encoding="utf-8") as f:
    f.write(content)
