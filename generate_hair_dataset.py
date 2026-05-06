import csv
import random

concerns = ["Hair Fall", "Dandruff / Itchy Scalp", "Dry & Frizzy Hair", "Oily Scalp", "Hair Thinning"]
age_groups = ["Below 18", "18-25", "26-35", "36-50", "Above 50"]
hair_types = ["Straight", "Wavy", "Curly", "Thick / Coarse", "Fine"]
wash_freq = ["Daily", "Alternate days", "Twice a week", "Once a week"]
oil_use = ["Yes (regularly)", "Sometimes", "No"]
treatments = ["No", "Hair coloring / bleaching", "Keratin / smoothening / rebonding", "Medical treatments (hair fall treatment)"]

remedies = {
    "Hair Fall": [(101, "Fenugreek seeds, curd", "Apply fenugreek mask", "soak and grind", "30 mins", "2"), (102, "Onion juice, aloe vera", "Apply diluted onion juice", "extract juice and mix", "20 mins", "3"), (103, "Rosemary water", "Use rosemary water spray", "boil and cool", "leave on", "daily")],
    "Dandruff / Itchy Scalp": [(201, "Neem leaves, water", "Use neem water rinse", "boil and strain", "15 mins", "2"), (202, "Aloe vera gel, lemon", "Apply aloe and lemon", "mix and apply to scalp", "20 mins", "3"), (203, "Curd, tea tree oil", "Apply curd and tea tree oil", "mix a few drops", "30 mins", "2")],
    "Dry & Frizzy Hair": [(301, "Banana, honey", "Banana honey mask", "mash and mix", "40 mins", "2"), (302, "Aloe vera, flaxseed", "Apply flaxseed gel", "boil flaxseeds to gel", "30 mins", "2"), (303, "Coconut milk", "Apply coconut milk mask", "apply warm milk", "45 mins", "1")],
    "Oily Scalp": [(401, "Green tea, lemon", "Green tea rinse", "brew and cool", "15 mins", "2"), (402, "Apple cider vinegar", "Diluted ACV rinse", "dilute with water", "10 mins", "2"), (403, "Cucumber, aloe vera", "Cucumber cooling mask", "blend and apply", "20 mins", "3")],
    "Hair Thinning": [(501, "Castor oil, coconut oil", "Massage castor oil", "warm and massage", "overnight", "2"), (502, "Amla powder, curd", "Amla mask", "mix into paste", "30 mins", "2"), (503, "Fenugreek, coconut oil", "Fenugreek infused oil", "infuse in warm oil", "overnight", "3")]
}

with open("dataset/hair/hair_recommendation_dataset.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "remedy_code", "main_concern", "age_group", "natural_hair_type", 
        "wash_frequency", "oil_usage", "previous_treatment", "ingredients", "recommended_remedy",
        "preparation", "usage_duration", "times_per_week"
    ])
    
    for _ in range(1000):
        concern = random.choice(concerns)
        htype = random.choice(hair_types)
        
        # Pick remedy based on concern and hair type
        rems = remedies[concern]
        if htype == "Fine" and concern == "Hair Fall":
            rem = rems[2] # Rosemary
        elif htype == "Dry" and concern == "Dandruff / Itchy Scalp":
            rem = rems[2] # Curd
        else:
            rem = random.choice(rems)
            
        code, ings, rec, prep, duration, freq = rem
        
        writer.writerow([
            code, concern, random.choice(age_groups), htype,
            random.choice(wash_freq), random.choice(oil_use), random.choice(treatments),
            ings, rec, prep, duration, freq
        ])

print("Hair dataset generated.")
