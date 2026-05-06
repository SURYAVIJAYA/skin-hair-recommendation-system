import csv
import math
from pathlib import Path

try:
    from PIL import Image, ImageStat
except ImportError:
    Image = None
    ImageStat = None


BASE_DIR = Path(__file__).resolve().parent.parent
HAIR_DATASET_PATH = BASE_DIR / "dataset" / "hair" / "hair_recommendation_dataset.csv"
SKIN_DATASET_PATH = BASE_DIR / "dataset" / "skin" / "skin_recommendation_dataset.csv"
SKIN_IMAGE_DATASET_DIR = BASE_DIR / "dataset" / "skin"
SKIN_IMAGE_MANIFEST_PATH = BASE_DIR / "dataset" / "skin" / "skin_image_training_manifest.csv"
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class HairRecommendationModel:
    def __init__(self):
        self.samples = []
        self.pipeline = None
        self.remedy_map = {}
        self.required_fields = [
            "main_concern",
            "age_group",
            "natural_hair_type",
            "wash_frequency",
            "oil_usage",
            "previous_treatment",
        ]

    @staticmethod
    def normalize(value):
        return str(value or "").strip().lower()

    def train(self, dataset_path):
        import pandas as pd
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.preprocessing import OneHotEncoder
        from sklearn.compose import ColumnTransformer
        from sklearn.pipeline import Pipeline
        import csv

        self.samples = []
        with dataset_path.open(newline="", encoding="utf-8") as dataset_file:
            rows = list(csv.DictReader(dataset_file))
            for row in rows:
                self.samples.append(row)

        df = pd.DataFrame(rows)
        if df.empty:
            return

        # Prepare X and y
        X = df[self.required_fields]
        y = df['remedy_code']

        # Store remedy information
        self.remedy_map = df.drop_duplicates('remedy_code').set_index('remedy_code').to_dict('index')

        preprocessor = ColumnTransformer(
            transformers=[
                ('cat', OneHotEncoder(handle_unknown='ignore'), self.required_fields)
            ])

        self.pipeline = Pipeline(steps=[('preprocessor', preprocessor),
                                        ('classifier', RandomForestClassifier(n_estimators=50, random_state=42))])
        self.pipeline.fit(X, y)

    def predict(self, answers):
        import pandas as pd

        if not hasattr(self, 'pipeline') or not self.pipeline:
            return None

        raw_concerns = answers.get("main_concerns", answers.get("main_concern", []))
        if isinstance(raw_concerns, str):
            raw_concerns = [c.strip() for c in raw_concerns.split(",") if c.strip()]

        normalized_concerns = [self.normalize(c) for c in raw_concerns if c]

        if not normalized_concerns:
            return None

        all_matches_by_concern = []
        for concern in raw_concerns:
            input_dict = {field: answers.get(field, "") for field in self.required_fields}
            input_dict["main_concern"] = concern

            X_new = pd.DataFrame([input_dict])
            probas = self.pipeline.predict_proba(X_new)[0]
            classes = self.pipeline.classes_

            scored_matches = [(probas[i], classes[i]) for i in range(len(classes))]
            scored_matches.sort(key=lambda item: item[0], reverse=True)
            
            # Filter matches for this concern
            concern_matches = []
            for proba, remedy_code in scored_matches:
                remedy_info = self.remedy_map[str(remedy_code)]
                if self.normalize(remedy_info["main_concern"]) == self.normalize(concern):
                    concern_matches.append((proba, remedy_code))
            
            all_matches_by_concern.append(concern_matches)

        results = []
        seen_remedies = set()
        
        idx = 0
        while len(results) < 3:
            added_in_round = False
            for concern_matches in all_matches_by_concern:
                if idx < len(concern_matches):
                    proba, remedy_code = concern_matches[idx]
                    if remedy_code not in seen_remedies:
                        seen_remedies.add(remedy_code)
                        remedy_info = self.remedy_map[str(remedy_code)]
                        results.append({
                            "remedy_code": remedy_code,
                            "main_concern": remedy_info["main_concern"],
                            "age_group": remedy_info["age_group"],
                            "natural_hair_type": remedy_info["natural_hair_type"],
                            "wash_frequency": remedy_info["wash_frequency"],
                            "oil_usage": remedy_info["oil_usage"],
                            "previous_treatment": remedy_info["previous_treatment"],
                            "ingredients": remedy_info["ingredients"],
                            "remedy": remedy_info.get("recommended_remedy", remedy_info.get("remedy", "")),
                            "preparation": remedy_info.get("preparation", ""),
                            "usage_duration": remedy_info.get("usage_duration", ""),
                            "times_per_week": remedy_info.get("times_per_week", ""),
                            "confidence": round(proba * 100, 2)
                        })
                        added_in_round = True
                        if len(results) >= 3:
                            break
            if not added_in_round:
                break
            idx += 1

        return results


class SkinRecommendationModel:
    def __init__(self):
        self.samples = []
        self.image_labels = {}
        self.image_profiles = []
        self.pipeline = None
        self.remedy_map = {}
        self.required_fields = [
            "main_concern",
            "skin_type",
            "age_group",
            "past_treatments",
            "sun_exposure",
            "water_intake",
            "food_habit",
        ]

    @staticmethod
    def normalize(value):
        return str(value or "").strip().lower()

    @classmethod
    def split_ingredients(cls, value):
        return [
            cls.normalize(item)
            for item in str(value or "").split(",")
            if cls.normalize(item)
        ]

    @staticmethod
    def has_blocked_ingredient(avoided, blocked_tokens):
        return any(
            avoided_item in blocked_item or blocked_item in avoided_item
            for avoided_item in avoided
            for blocked_item in blocked_tokens
        )

    @staticmethod
    def image_feature_vector(image_file):
        if Image is None:
            return None

        image = Image.open(image_file)
        image.verify()

        image_file.seek(0)
        image = Image.open(image_file).convert("RGB")
        image.thumbnail((96, 96))

        stat = ImageStat.Stat(image)
        mean = [channel / 255 for channel in stat.mean]
        stddev = [channel / 255 for channel in stat.stddev]
        brightness = sum(mean) / 3
        red_green_gap = mean[0] - mean[1]
        red_blue_gap = mean[0] - mean[2]
        contrast = sum(stddev) / 3

        return mean + stddev + [brightness, red_green_gap, red_blue_gap, contrast]

    @staticmethod
    def vector_distance(left, right):
        return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right)))

    def train_image_profiles_from_folders(self, image_dataset_dir):
        concern_labels = {
            self.normalize(sample["main_concern"]): sample["main_concern"]
            for sample in self.samples
        }

        for folder in image_dataset_dir.iterdir():
            if not folder.is_dir():
                continue

            label = concern_labels.get(self.normalize(folder.name), folder.name)
            self.image_labels[self.normalize(label)] = label

            for image_path in folder.iterdir():
                if (
                    not image_path.is_file()
                    or image_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS
                ):
                    continue

                try:
                    with image_path.open("rb") as image_file:
                        features = self.image_feature_vector(image_file)
                except Exception:
                    continue

                if features:
                    self.image_profiles.append(
                        {
                            "label": label,
                            "features": features,
                            "path": str(image_path.relative_to(BASE_DIR)),
                        }
                    )

    def train_image_labels_from_manifest(self, image_manifest_path):
        import csv
        if not image_manifest_path.exists():
            return

        with image_manifest_path.open(newline="", encoding="utf-8") as manifest_file:
            rows = csv.DictReader(manifest_file)
            for row in rows:
                label = row.get("label", "")
                if label:
                    self.image_labels[self.normalize(label)] = label

    def train(self, dataset_path, image_dataset_dir, image_manifest_path=None):
        import pandas as pd
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.preprocessing import OneHotEncoder
        from sklearn.compose import ColumnTransformer
        from sklearn.pipeline import Pipeline
        import csv

        self.samples = []
        with dataset_path.open(newline="", encoding="utf-8") as dataset_file:
            rows = list(csv.DictReader(dataset_file))
            for row in rows:
                row["ingredient_tokens"] = self.split_ingredients(row["ingredients"])
                self.samples.append(row)

        df = pd.DataFrame(rows)

        if not df.empty:
            X = df[self.required_fields]
            y = df['remedy_code']

            self.remedy_map = df.drop_duplicates('remedy_code').set_index('remedy_code').to_dict('index')

            preprocessor = ColumnTransformer(
                transformers=[
                    ('cat', OneHotEncoder(handle_unknown='ignore'), self.required_fields)
                ])

            self.pipeline = Pipeline(steps=[('preprocessor', preprocessor),
                                            ('classifier', RandomForestClassifier(n_estimators=50, random_state=42))])
            self.pipeline.fit(X, y)

        if Image is not None and image_dataset_dir.exists():
            self.train_image_profiles_from_folders(image_dataset_dir)
        elif image_manifest_path:
            self.train_image_labels_from_manifest(image_manifest_path)

    def predict_image_concern_from_file(self, image_path):
        if not image_path:
            return None

        image_path = Path(image_path)
        extension = image_path.suffix.lower()
        if extension and extension not in ALLOWED_IMAGE_EXTENSIONS:
            raise ValueError("Please upload a JPG, PNG, or WEBP skin image.")

        if Image is None:
            return {
                "concern": None,
                "confidence": 0,
                "status": "Install Pillow to enable image analysis.",
            }

        if not self.image_profiles:
            return {
                "concern": None,
                "confidence": 0,
                "status": "No skin image training profiles are available.",
            }

        try:
            with image_path.open("rb") as image_file:
                features = self.image_feature_vector(image_file)
        except Exception as exc:
            raise ValueError("Selected file could not be verified as a skin image.") from exc

        return self.predict_image_concern_from_features(features)

    def predict_image_concern(self, image):
        if not image:
            return None

        filename = image.filename or ""
        extension = Path(filename).suffix.lower()
        if extension and extension not in ALLOWED_IMAGE_EXTENSIONS:
            raise ValueError("Please upload a JPG, PNG, or WEBP skin image.")

        if Image is None:
            return {
                "concern": None,
                "confidence": 0,
                "status": "Install Pillow to enable image analysis.",
            }

        if not self.image_profiles:
            return {
                "concern": None,
                "confidence": 0,
                "status": "No skin image training profiles are available.",
            }

        try:
            features = self.image_feature_vector(image.stream)
        except Exception as exc:
            raise ValueError("Uploaded file could not be verified as a skin image.") from exc
        finally:
            image.stream.seek(0)

        return self.predict_image_concern_from_features(features)

    def predict_image_concern_from_features(self, features):
        distances = [
            (self.vector_distance(features, profile["features"]), profile["label"])
            for profile in self.image_profiles
        ]
        distances.sort(key=lambda item: item[0])

        votes = {}
        for distance, label in distances[:9]:
            votes[label] = votes.get(label, 0) + (1 / (distance + 0.0001))

        detected_label, detected_score = max(votes.items(), key=lambda item: item[1])
        total_score = sum(votes.values()) or 1

        return {
            "concern": detected_label,
            "confidence": round((detected_score / total_score) * 100),
            "status": "Skin image verified and analysed.",
        }

    def predict(self, answers):
        import pandas as pd

        if not hasattr(self, 'pipeline') or not self.pipeline:
            return None

        raw_concerns = answers.get("main_concerns", [])
        if isinstance(raw_concerns, str):
            raw_concerns = [c.strip() for c in raw_concerns.split(",") if c.strip()]

        normalized_concerns = [self.normalize(c) for c in raw_concerns if c]

        avoided = set(self.split_ingredients(answers.get("allergic_ingredients")))
        avoided.update(self.split_ingredients(answers.get("avoid_ingredients")))

        if not normalized_concerns:
            return None

        all_matches_by_concern = []
        for concern in raw_concerns:
            input_dict = {field: answers.get(field, "") for field in self.required_fields}
            input_dict["main_concern"] = concern

            X_new = pd.DataFrame([input_dict])
            probas = self.pipeline.predict_proba(X_new)[0]
            classes = self.pipeline.classes_

            scored_matches = []
            for idx, remedy_code in enumerate(classes):
                remedy_info = self.remedy_map[str(remedy_code)]
                blocked_tokens = set(self.split_ingredients(remedy_info["ingredients"]))
                if avoided and self.has_blocked_ingredient(avoided, blocked_tokens):
                    continue
                if self.normalize(remedy_info["main_concern"]) == self.normalize(concern):
                    scored_matches.append((probas[idx], remedy_code))

            scored_matches.sort(key=lambda item: item[0], reverse=True)
            all_matches_by_concern.append(scored_matches)

        results = []
        seen_remedies = set()

        idx = 0
        while len(results) < 3:
            added_in_round = False
            for concern_matches in all_matches_by_concern:
                if idx < len(concern_matches):
                    proba, remedy_code = concern_matches[idx]
                    if remedy_code not in seen_remedies:
                        seen_remedies.add(remedy_code)
                        remedy_info = self.remedy_map[str(remedy_code)]
                        results.append({
                            "remedy_code": remedy_code,
                            "main_concern": remedy_info["main_concern"],
                            "skin_type": remedy_info["skin_type"],
                            "age_group": remedy_info["age_group"],
                            "past_treatments": remedy_info["past_treatments"],
                            "sun_exposure": remedy_info["sun_exposure"],
                            "water_intake": remedy_info["water_intake"],
                            "food_habit": remedy_info["food_habit"],
                            "ingredients": remedy_info["ingredients"],
                            "remedy": remedy_info.get("recommended_remedy", remedy_info.get("remedy", "")),
                            "preparation": remedy_info.get("preparation", ""),
                            "usage_duration": remedy_info.get("usage_duration", ""),
                            "times_per_week": remedy_info.get("times_per_week", ""),
                            "confidence": round(proba * 100, 2)
                        })
                        added_in_round = True
                        if len(results) >= 3:
                            break
            if not added_in_round:
                break
            idx += 1

        return results


def load_models():
    hair_model = HairRecommendationModel()
    hair_model.train(HAIR_DATASET_PATH)

    skin_model = SkinRecommendationModel()
    skin_model.train(SKIN_DATASET_PATH, SKIN_IMAGE_DATASET_DIR, SKIN_IMAGE_MANIFEST_PATH)

    return hair_model, skin_model
