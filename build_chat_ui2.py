import re

with open("desktop_app.py", "r", encoding="utf-8") as f:
    content = f.read()

chatbot_code = """class CareChatbot(ttk.Frame):
    def __init__(self, parent, title, questions, done_callback, app_ref):
        super().__init__(parent)
        self.app_ref = app_ref
        self.title = title
        self.questions = questions
        self.done_callback = done_callback
        self.answers = {}
        self.current_q = 0
        
        # Header
        header = tk.Frame(self, bg="#ffffff", padx=15, pady=15)
        header.pack(fill="x")
        tk.Label(header, text=title, bg="#ffffff", fg="#333333", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        tk.Label(header, text="Please answer the following questions.", bg="#ffffff", fg="#777777", font=("Segoe UI", 10)).pack(anchor="w")
        
        # Chat area
        self.canvas = tk.Canvas(self, bg="#f0f2f5", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg="#f0f2f5")
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.bind('<Configure>', self._on_canvas_configure)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        
        self.options_frame = None
        self._next_question()

    def destroy(self):
        self.canvas.unbind_all("<MouseWheel>")
        super().destroy()

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    def _add_bot_bubble(self, text):
        bubble_frame = tk.Frame(self.scrollable_frame, bg="#ffffff", padx=15, pady=10)
        bubble_frame.pack(anchor="w", padx=20, pady=10)
        lbl = tk.Label(bubble_frame, text=text, bg="#ffffff", fg="#333333", font=("Segoe UI", 11), justify="left", wraplength=400)
        lbl.pack()
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def _add_user_bubble(self, text):
        bubble_frame = tk.Frame(self.scrollable_frame, bg="#dcf8c6", padx=15, pady=10)
        bubble_frame.pack(anchor="e", padx=20, pady=10)
        lbl = tk.Label(bubble_frame, text=text, bg="#dcf8c6", fg="#333333", font=("Segoe UI", 11), justify="right", wraplength=400)
        lbl.pack()
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)
        
    def _display_options(self, question):
        if self.options_frame:
            self.options_frame.destroy()
            
        self.options_frame = tk.Frame(self.scrollable_frame, bg="#f0f2f5")
        self.options_frame.pack(fill="x", padx=20, pady=5)
        
        if question["field"] == "image":
            btn = tk.Button(self.options_frame, text="Upload Image", bg="#128C7E", fg="white", font=("Segoe UI", 11, "bold"), relief="flat", command=self._upload_image, pady=8)
            btn.pack(fill="x", pady=5)
            skip_btn = tk.Button(self.options_frame, text="Skip", bg="#ffffff", fg="#128C7E", font=("Segoe UI", 11, "bold"), relief="flat", command=lambda: self._handle_answer("skip", "Skipped image upload"), pady=8)
            skip_btn.pack(fill="x", pady=5)
            
        elif question.get("multi"):
            self.check_vars = {}
            for opt in question["options"]:
                var = tk.BooleanVar(value=False)
                self.check_vars[opt] = var
                chk = tk.Checkbutton(self.options_frame, text=opt, variable=var, bg="#f0f2f5", fg="#333333", font=("Segoe UI", 11), activebackground="#f0f2f5", anchor="w", padx=10, pady=2)
                chk.pack(fill="x", pady=1)
                
            def submit_multi():
                selected = [opt for opt, var in self.check_vars.items() if var.get()]
                if not selected:
                    from tkinter import messagebox
                    messagebox.showwarning("Warning", "Select at least one option!")
                    return
                self._handle_answer(",".join(selected), ", ".join(selected))
                
            btn = tk.Button(self.options_frame, text="Next", bg="#128C7E", fg="white", font=("Segoe UI", 11, "bold"), relief="flat", command=submit_multi, pady=8)
            btn.pack(fill="x", pady=10)
            
        else:
            for opt in question["options"]:
                btn = tk.Button(self.options_frame, text=opt, bg="#ffffff", fg="#128C7E", font=("Segoe UI", 11, "bold"), relief="flat", command=lambda o=opt: self._handle_answer(o, o), pady=8, anchor="w", padx=15)
                btn.pack(fill="x", pady=2)
                
        self.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def _handle_answer(self, value, display_text):
        if self.options_frame:
            self.options_frame.destroy()
            self.options_frame = None
            
        self._add_user_bubble(display_text)
        
        q = self.questions[self.current_q]
        if value != "skip":
            self.answers[q["field"]] = value
            
        self.current_q += 1
        self.after(400, self._next_question)

    def _next_question(self):
        if self.current_q >= len(self.questions):
            self._add_bot_bubble("Thank you! Generating your recommendation...")
            self.done_callback(self.answers)
            return

        q = self.questions[self.current_q]
        self._add_bot_bubble(q["label"])
        self.after(300, lambda: self._display_options(q))

    def _upload_image(self):
        from tkinter import filedialog
        import os
        file_path = filedialog.askopenfilename(
            title="Choose skin image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.webp"), ("All files", "*.*")],
        )
        if file_path:
            filename = os.path.basename(file_path)
            self._handle_answer(file_path, f"[Uploaded Image: {filename}]")

"""

hair_form_code = """
    def _open_hair_form(self):
        self._clear_window()
        self._build_page_header("Hair Recommendation Chat", show_back=True)
        page = ttk.Frame(self, padding=0)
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
        self.chat_ui.pack(side="left", fill="both", expand=True)
        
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
        page = ttk.Frame(self, padding=0)
        page.pack(fill="both", expand=True)

        questions = [
            {"field": "main_concerns", "label": "Please select one or multiple main skin concerns:", "options": SKIN_CONCERNS, "multi": True},
            {"field": "skin_type", "label": "What is your skin type?", "options": SKIN_OPTIONS["skin_type"]},
            {"field": "age_group", "label": "What is your age group?", "options": SKIN_OPTIONS["age_group"]},
            {"field": "past_treatments", "label": "Any past medical treatments?", "options": SKIN_OPTIONS["past_treatments"]},
            {"field": "sun_exposure", "label": "What is your typical sun exposure level?", "options": SKIN_OPTIONS["sun_exposure"]},
            {"field": "water_intake", "label": "How is your daily water intake?", "options": SKIN_OPTIONS["water_intake"]},
            {"field": "food_habit", "label": "How is your food habit/diet?", "options": SKIN_OPTIONS["food_habit"]},
            {"field": "allergic_ingredients", "label": "Are you allergic to any of these common ingredients? (Select one or multiple or None)", "options": ["Lemon", "Honey", "Dairy", "Besan", "Aloe Vera", "Rose Water", "None"], "multi": True},
            {"field": "image", "label": "Would you like to upload a skin image to help detect concerns (Optional)?", "options": []},
        ]
        
        self.chat_ui = CareChatbot(page, "Skin Profile Conversation", questions, self._recommend_skin_from_chat, self)
        self.chat_ui.pack(side="left", fill="both", expand=True)
        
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

pattern = re.compile(r"class CareChatbot\(ttk\.Frame\):.*?def _open_hair_form\(self\):.*?def _post_to_backend", re.DOTALL)
replacement_part = chatbot_code + "\n" + hair_form_code + "\n" + skin_form_code + "\n    def _post_to_backend"

content = pattern.sub(replacement_part, content)

with open("desktop_app.py", "w", encoding="utf-8") as f:
    f.write(content)
