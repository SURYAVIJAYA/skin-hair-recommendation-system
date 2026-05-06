from flask import Flask, jsonify, request

try:
    from .recommendation_models import load_models
except ImportError:
    from recommendation_models import load_models


app = Flask(__name__)
hair_model, skin_model = load_models()


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "*")
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/predict_hair", methods=["POST", "OPTIONS"])
def predict_hair():
    if request.method == "OPTIONS":
        return ("", 204)

    answers = {
        "main_concerns": request.form.get("main_concerns") or request.form.get("main_concern") or request.form.get("problem"),
        "age_group": request.form.get("age_group"),
        "natural_hair_type": request.form.get("natural_hair_type"),
        "wash_frequency": request.form.get("wash_frequency"),
        "oil_usage": request.form.get("oil_usage"),
        "previous_treatment": request.form.get("previous_treatment"),
    }

    if not answers["main_concerns"]:
        return jsonify({"error": "main_concerns is required"}), 400

    prediction = hair_model.predict(answers)

    if not prediction:
        return jsonify({"error": "No remedy found for selected hair profile"}), 404

    return jsonify({"remedy": prediction[0]["remedy"], "recommendations": prediction})


@app.route("/predict_skin", methods=["POST", "OPTIONS"])
def predict_skin():
    if request.method == "OPTIONS":
        return ("", 204)

    answers = {
        "main_concerns": request.form.get("main_concerns") or request.form.get("main_concern") or request.form.get("problem"),
        "skin_type": request.form.get("skin_type"),
        "age_group": request.form.get("age_group"),
        "past_treatments": request.form.get("past_treatments"),
        "sun_exposure": request.form.get("sun_exposure"),
        "water_intake": request.form.get("water_intake"),
        "food_habit": request.form.get("food_habit"),
        "allergic_ingredients": request.form.get("allergic_ingredients"),
        "avoid_ingredients": request.form.get("avoid_ingredients"),
    }

    if not answers["main_concerns"]:
        return jsonify({"error": "main_concerns is required"}), 400

    image = request.files.get("image")
    image_analysis = None

    if image:
        try:
            image_analysis = skin_model.predict_image_concern(image)
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        detected_concern = (image_analysis or {}).get("concern")
        if detected_concern:
            if answers.get("main_concerns"):
                answers["main_concerns"] += f",{detected_concern}"
            else:
                answers["main_concerns"] = detected_concern

    prediction = skin_model.predict(answers)

    if not prediction:
        return jsonify({"error": "No remedy found after applying ingredient filters"}), 404

    if image_analysis is None:
        image_analysis = {
            "concern": None,
            "confidence": 0,
            "status": "No image uploaded.",
        }

    return jsonify(
        {
            "remedy": prediction[0]["remedy"],
            "recommendations": prediction,
            "detected_concern": image_analysis.get("concern"),
            "image_confidence": image_analysis.get("confidence"),
            "image_status": image_analysis.get("status"),
        }
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "hair_model_rows": len(hair_model.samples),
            "skin_model_rows": len(skin_model.samples),
            "skin_image_labels": len(skin_model.image_labels),
            "skin_image_profiles": len(skin_model.image_profiles),
        }
    )


if __name__ == "__main__":
    app.run(debug=True)
