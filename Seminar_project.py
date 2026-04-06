import os
import smtplib
from collections import Counter
from email.message import EmailMessage
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

load_dotenv()
SMTP_EMAIL = os.getenv("EMAIL_USER")
SMTP_PASSWORD = os.getenv("EMAIL_PASS")

app = Flask(__name__)

# GLOBAL STORAGE
seminar_seats = {"Chemistry": 0, "AI_Coding": 0, "Marketing_Finance": 0}
MAX_SEATS = 20
enrolled_students = [] 

def send_email(recipient, subject, content):
    if not SMTP_EMAIL or not SMTP_PASSWORD:
        print(f"!!! Error: Credentials missing. Could not email {recipient}")
        return
    msg = EmailMessage()
    msg.set_content(content)
    msg['Subject'] = subject
    msg['From'] = SMTP_EMAIL
    msg['To'] = recipient
    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(SMTP_EMAIL, SMTP_PASSWORD)
            smtp.send_message(msg)
        print(f">>> Email sent to {recipient}")
    except Exception as e:
        print(f"!!! SMTP Error: {e}")

@app.route('/')
def home(): return render_template('index.html')

@app.route('/success')
def success(): return render_template('success.html')

@app.route('/admin')
def admin_panel():
    return render_template('admin.html', students=enrolled_students, counts=seminar_seats)

@app.route('/remove/<email>')
def remove_student(email):
    for student in enrolled_students:
        if student['email'] == email:
            seminar_seats[student['seminar']] -= 1
            enrolled_students.remove(student)
            break 
    return admin_panel()
@app.route('/webhook-cat1', methods=['POST'])
def webhook_cat1():
    data = request.json
    email = data.get('email')
    raw_ans = data.get('answers') 
    
    # Clean data: lowercase and remove any weird brackets/quotes from Google
    ans = [str(a).strip().lower().replace("[", "").replace("]", "").replace("'", "") for a in raw_ans]
    
    print(f"--- Processing Category 1 ---")
    print(f"Cleaned Answers: {ans}")

    # 1. THE BLACKLIST (The "Option 4" Rejections)
    # Add the EXACT text of the "Option 4" answers that you want to REJECT.
    # If 'scientific / research-based' is a GOOD answer, REMOVE IT from this list!
    blacklist = [
        "none of the above", 
        "not interested", 
        "i don't have a computer",
        "option 4" # Put the real text of your disqualifying answers here
    ]

    # Check if any answer they gave matches our blacklist
    if any(bad_word in ans for bad_word in blacklist):
        send_email(email, "Seminar Update", "We apologize, but you do not meet the criteria.")
        return jsonify({"status": "rejected"}), 200

    # 2. THE SCORING LOGIC (Ignore the 1st answer 'hsc')
    logic_answers = ans[1:] 
    
    # We look for keywords to decide the seminar
    chem_score = sum(1 for a in logic_answers if "chem" in a or "med" in a or "lab" in a or "scientific" in a)
    tech_score = sum(1 for a in logic_answers if "cod" in a or "tech" in a or "soft" in a or "engineer" in a)
    biz_score = sum(1 for a in logic_answers if "mark" in a or "fin" in a or "budg" in a or "sale" in a)

    print(f"Scores -> Chem: {chem_score}, Tech: {tech_score}, Biz: {biz_score}")

    selected_seminar = None
    msg = ""

    # Check if they hit the majority (at least 3 matching answers)
    if chem_score >= 3:
        selected_seminar = "Chemistry"
        msg = "You are confirmed for Chemistry on Tuesday (1pm - 5pm)."
    elif tech_score >= 3:
        selected_seminar = "AI_Coding"
        msg = "You are confirmed for AI / Coding on Wednesday/Thursday (1pm - 5pm)."
    elif biz_score >= 3:
        selected_seminar = "Marketing_Finance"
        msg = "You are confirmed for Digital Marketing / Finance on Monday/Friday (1pm - 5pm)."

    # 3. ENROLLMENT
    if selected_seminar:
        if seminar_seats[selected_seminar] < MAX_SEATS:
            seminar_seats[selected_seminar] += 1
            enrolled_students.append({"email": email, "seminar": selected_seminar})
            send_email(email, "Confirmation", msg)
        else:
            send_email(email, "Seminar Full", f"Sorry, {selected_seminar} is full.")
    else:
        send_email(email, "Seminar Update", "Your answers were too mixed to match a path.")

    return jsonify({"status": "processed"}), 200
# --- CATEGORY 2: RECOMMENDATION ---
@app.route('/webhook-cat2', methods=['POST'])
def webhook_cat2():
    data = request.json
    email = data.get('email')
    raw_ans = data.get('answers')
    
    ans = [str(a).strip().lower().replace("[", "").replace("]", "").replace("'", "") for a in raw_ans]
    form1_link = "https://forms.gle/kzDCKpESE7kRZhvz6"

    print(f"Cat 2 Processing: {ans}")

    # KEYWORD SCORING (Majority Rule)
    scores = {
        "Chemistry": sum(1 for a in ans if any(k in a for k in ["chem", "med", "lab", "scient"])),
        "Coding": sum(1 for a in ans if any(k in a for k in ["cod", "tech", "soft", "engin", "comput"])),
        "Artificial Intelligence": sum(1 for a in ans if any(k in a for k in ["ai ", "intell", "robot", "learn"])),
        "Digital Marketing": sum(1 for a in ans if any(k in a for k in ["mark", "social", "ads", "content"])),
        "Finance & Budgeting": sum(1 for a in ans if any(k in a for k in ["fin", "budg", "sale", "money", "invest"]))
    }

    # Get the highest scoring category
    recommendation = max(scores, key=scores.get)

    if scores[recommendation] > 0:
        body = f"Based on your interests, we recommend the {recommendation} seminar. Sign up here: {form1_link}"
        send_email(email, "Our Recommendation", body)
    else:
        print("No recommendation found for Cat 2")
    
    return jsonify({"status": "processed"}), 200

if __name__ == '__main__':
    app.run(port=5000, debug=True)