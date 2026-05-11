Glow vth Flow is a personalized health and wellness application designed to provide natural, botanical remedy recommendations for skin and hair concerns. By leveraging machine learning, the system analyzes user-provided data (age, skin type, lifestyle, habits) and skin images to suggest the most effective natural ingredients, preparation methods, and usage routines.

Technologies Used
Programming Language: Python 3.x
UI Framework: Tkinter (Desktop Application) with custom canvas-based rendering for a luxury aesthetic.
Backend Framework: Flask (REST API for model serving and data processing).
Machine Learning: Scikit-learn (Random Forest Classifier, ML Pipelines) for predictive analysis.
Data Handling: Pandas & NumPy for dataset processing; JSON for user management.
Image Processing: Pillow (PIL) for skin image analysis and UI asset management.
Security: Hashlib (SHA-256 password hashing with unique salts).
Core Features
AI Recommendation Engine: Uses Random Forest models to predict the best natural remedies based on multi-factor user profiles.
Skin Image Analysis: Analyzes uploaded photos to detect skin concerns (e.g., acne, pigmentation) using feature vector extraction.
Interactive Chatbot: A seamless, conversational UI that guides users through diagnostic questions.
Secure User Management: Full authentication system including registration, login, and identity-verified password reset.
Admin Control Panel: A dedicated, secure portal for administrators to monitor user activity, manage remedy datasets, and retrain AI models.
History & Reports: Personalized dashboard where users can track their past analysis results and recommendations.
Premium Design: A high-fidelity "botanical luxury" UI featuring dark/gold aesthetics, glassmorphism, and smooth transitions.
How to Run the Project
Prerequisites: Ensure Python 3.10+ is installed on your system.
Install Dependencies:
bash
pip install -r backend/requirements.txt
pip install -r desktop_requirements.txt
Start the Backend: Run run_backend.bat or use the command:
bash
python backend/app.py
Launch the Desktop App: Run run_desktop.bat or use the command:
bash
python desktop_app.py
Author Details
Author: Maduthuri Surya Vijaya
Project Type: MCA Final Year Project
Academic Year: 2025-2026
