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
"""

# Replace CareChatbot using regex
pattern = re.compile(r"class CareChatbot\(ttk\.Frame\):.*?class RecommendationDesktopApp\(tk\.Tk\):", re.DOTALL)
content = pattern.sub(chatbot_code + "\n\nclass RecommendationDesktopApp(tk.Tk):", content)

with open("desktop_app.py", "w", encoding="utf-8") as f:
    f.write(content)
