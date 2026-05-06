import csv
import random

concerns_map = {
    "Acne": [
        (101, "Aloe Vera, Tea Tree", "Aloe Tea Tree Gel", "extract gel, mix drops", "15 mins", "4", "Aloe_Tea_Tree.png", "Aloe_TeaTree_Ing.png"),
        (1012, "Neem, Rose Water", "Neem Face Pack", "mix paste", "20 mins", "3", "Neem_Pack.png", "Neem_Ing.png"),
        (1013, "Salicylic Acid, Niacinamide", "Salicylic Serum", "apply drops", "leave on", "daily", "Salicylic.png", "Salicylic_Ing.png")
    ],
    "Pigmentation": [
        (109, "Besan, Turmeric, Lemon", "Ubtan", "mix with water or milk", "20 mins", "3", "Ubtan.png", "Ubtan_Ing.png"),
        (1092, "Potato juice, Honey", "Potato Honey Mask", "mix juice and apply", "15 mins", "3", "Potato_Honey.png", "Potato_Honey_Ing.png"),
        (1093, "Papaya extract, Aloe Vera", "Papaya Gel", "apply evenly", "20 mins", "2", "Papaya_Gel.png", "Papaya_Gel_Ing.png")
    ],
    "Dark Spots": [
        (103, "Potato juice, Lemon", "Potato Lemon Pack", "mix juice and apply", "15 mins", "3", "Potato_Lemon.png", "Potato_Lemon_Ing.png"),
        (1032, "Tomato juice, Curd", "Tomato Curd Mask", "mix and apply", "20 mins", "2", "Tomato_Curd.png", "Tomato_Curd_Ing.png"),
        (1033, "Vitamin C, Hyaluronic Acid", "Vitamin C Serum", "apply drops", "leave on", "daily", "VitC.png", "VitC_Ing.png")
    ],
    "Blackheads": [
        (102, "Charcoal, Clay", "Charcoal Mask", "mix with water", "20 mins", "2", "Charcoal_Mask.png", "Charcoal_Clay.png"),
        (1022, "Oatmeal, Yogurt", "Oatmeal Scrub", "mix and scrub gently", "10 mins", "2", "Oatmeal_Scrub.png", "Oatmeal_Yogurt.png"),
        (1023, "Green Tea, Sugar", "Green Tea Scrub", "mix and scrub", "15 mins", "2", "GreenTea_Scrub.png", "GreenTea_Sugar.png")
    ],
    "Whiteheads": [
        (117, "Rice flour, Curd", "Rice Flour Scrub", "mix and scrub gently", "15 mins", "2", "Rice_Curd.png", "Rice_Curd_Ing.png"),
        (1172, "Baking soda, Water", "Baking Soda Paste", "apply on affected area", "10 mins", "2", "Baking_Soda.png", "Baking_Soda_Ing.png"),
        (1173, "Aloe Vera, Lemon", "Aloe Lemon Mask", "mix and apply", "15 mins", "3", "Aloe_Lemon.png", "Aloe_Lemon_Ing.png")
    ],
    "Pimples": [
        (110, "Neem, Honey", "Neem Honey Mask", "mix paste", "15 mins", "4", "Neem_Honey.png", "Neem_Honey_Ing.png"),
        (1102, "Tea Tree Oil, Coconut Oil", "Tea Tree Spot Treatment", "apply directly", "leave on", "daily", "TeaTree_Spot.png", "TeaTree_Oil.png"),
        (1103, "Turmeric, Sandalwood", "Turmeric Sandalwood Paste", "mix with water", "20 mins", "3", "Turmeric_Sandalwood.png", "Turmeric_Sandal.png")
    ],
    "Dryness": [
        (105, "Oatmeal, Milk", "Oatmeal Milk Scrub", "soak and scrub", "15 mins", "2", "Oatmeal_Milk.png", "Oatmeal_Milk_Ing.png"),
        (1052, "Honey, Banana", "Honey Banana Mask", "mash and apply", "20 mins", "3", "Honey_Banana.png", "Honey_Banana_Ing.png"),
        (1053, "Avocado, Olive Oil", "Avocado Mask", "mash and mix", "20 mins", "2", "Avocado.png", "Avocado_Ing.png")
    ],
    "Pores": [
        (108, "Tomato, Multani Mitti", "Tomato Clay Pack", "mix pulp and clay", "20 mins", "2", "Tomato_Clay.png", "Tomato_Clay_Ing.png"),
        (1082, "Egg white, Lemon", "Egg White Mask", "whisk and apply", "15 mins", "2", "Egg_White.png", "Egg_White_Ing.png"),
        (1083, "Cucumber juice", "Cucumber Toner", "apply with cotton", "leave on", "daily", "Cucumber.png", "Cucumber_Ing.png")
    ],
    "Less Glow": [
        (106, "Turmeric, Curd", "Turmeric Curd Pack", "mix paste", "20 mins", "3", "Turmeric_Curd.png", "Turmeric_Curd_Ing.png"),
        (1062, "Papaya, Honey", "Papaya Honey Mask", "mash and apply", "20 mins", "3", "Papaya_Honey.png", "Papaya_Honey_Ing.png"),
        (1063, "Saffron, Milk", "Saffron Milk Pack", "soak and apply", "20 mins", "2", "Saffron_Milk.png", "Saffron_Milk_Ing.png")
    ]
}

skin_types = ["Oily", "Dry", "Normal", "Combination", "Sensitive"]
age_groups = ["All ages", "Below 18", "18-25", "26-35", "36-50", "Above 50"]
past_treatments = ["No", "Creams / Ointments", "Clinical Treatments", "Oral Medications"]
sun_exposure = ["Low", "Medium", "High"]
water_intake = ["Low", "Medium", "High"]
food_habit = ["Spicy", "Dairy", "Junk", "Balanced Diet"]
severities = ["Mild", "Moderate", "Severe"]

with open("dataset/skin/skin_recommendation_dataset.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "concern_code", "main_concern", "skin_type", "age_group", "past_treatments", 
        "sun_exposure", "water_intake", "food_habit", "severity", "remedy_code", "ingredients", "recommended_remedy", 
        "preparation", "usage_duration", "times_per_week", "remedy_image", "ingredients_image", "avoid_if_contains"
    ])
    
    rows = []
    # Generate ~2000 rows
    for i in range(2000):
        concern = random.choice(list(concerns_map.keys()))
        skin_type = random.choice(skin_types)
        remedy_data_list = concerns_map[concern]
        remedy_data = random.choice(remedy_data_list)
        remedy_code, ingredients, recommended_remedy, preparation, usage_duration, times_per_week, remedy_image, ingredients_image = remedy_data
        
        # Add some random variations to ingredients based on skin type
        if skin_type == "Dry":
            ingredients += ", Milk"
        elif skin_type == "Oily":
            ingredients += ", Lemon"
            
        avoid = []
        if "Lemon" in ingredients:
            avoid.append("Lemon")
        if "Milk" in ingredients or "Curd" in ingredients:
            avoid.append("Dairy")
            
        writer.writerow([
            list(concerns_map.keys()).index(concern) + 1,
            concern,
            skin_type,
            random.choice(age_groups),
            random.choice(past_treatments),
            random.choice(sun_exposure),
            random.choice(water_intake),
            random.choice(food_habit),
            random.choice(severities),
            remedy_code,
            ingredients,
            recommended_remedy,
            preparation,
            usage_duration,
            times_per_week,
            remedy_image,
            ingredients_image,
            ", ".join(avoid)
        ])
        
print("Dataset generated.")
