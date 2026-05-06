# Skin Dataset

This folder now contains two dataset parts:

1. `skin_recommendation_dataset.csv`
   - Trains the remedy recommendation logic.
   - Uses questionnaire fields such as skin concern, skin type, age group, medicine history, previous treatment, food habits, water intake, sun exposure, sunscreen usage, sensitivity, and ingredient filters.
   - `avoid_if_contains` is used to block remedies when the user enters allergy or avoid ingredients.

2. Skin image folders
   - Train the image classification model directly from subfolders inside `dataset/skin`.
   - Each folder name is treated as the class label, and every JPG, JPEG, PNG, or WEBP inside that folder becomes a training image.
   - Labels currently available:
     - `Acne`
     - `Whiteheads`
     - `Blackheads`
     - `DrySkin`
     - `Pigmentation`
     - `Darkspots`

`skin_image_training_manifest.csv` is kept only as reference metadata. The Flask backend trains the image model from the folders automatically when the app starts.
