import csv
import requests
from datetime import datetime
import statistics

INPUT_CSV = "test/question_set.csv"
OUTPUT_CSV = f"test/responses/eluvio_model_answers_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

ASK_URL = "http://127.0.0.1:5000/ask"       
ASK_LLM_URL = "http://127.0.0.1:5000/ask_llm"  

def check_answer(correct: str, my_answer: str) -> int:
    grading_prompt = (
        "You are a grader evaluating how well a student's answer matches the correct answer. "
        "Grade based on whether the student captures the correct idea. Extra correct details should not lower the grade. Only penalize if the student misses the main idea or adds incorrect information. "
        "Assign a grade from 1 to 5:\n"
        "1 = student answer is irrelevant or completely wrong\n"
        "2 = student answer only contains a small part of the key points in the correct answer\n"
        "3 = student answer misses major key points or states key points incorrectly\n"
        "4 = student answer captures most key points in the correct answer but not all, or has minor inaccuracies\n"
        "5 = student answer captures all the key points in the correct answer (extra correct details are fine)\n\n"
        f"Correct Answer:\n{correct}\n\n"
        f"Student Answer:\n{my_answer}\n\n"
        "Return only the numbers 1, 2, 3, 4, 5. Do not include any explanation."
    )
    try:
        resp = requests.post(ASK_LLM_URL, json={"prompt": grading_prompt}, timeout=30)
        if resp.status_code == 200:
            text = resp.json().get("response", "").strip()
            print(text)
            for token in text.split():
                if token.isdigit() and 1 <= int(token) <= 5:
                    return int(token)
        return 3  
    except Exception as e:
        print("Grading failed:", e)
        return 3

def main():
    grades_easy = []
    grades_hard = []
    grades_random = []

    with open(INPUT_CSV, newline="", encoding="utf-8") as fin, \
         open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as fout:

        reader = csv.DictReader(fin)
        fieldnames = reader.fieldnames + ["My Answer", "Grade"]
        writer = csv.DictWriter(fout, fieldnames=fieldnames)
        writer.writeheader()

        for idx, row in enumerate(reader, start=1):
            question = row["Question"]
            try:
                response = requests.post(ASK_URL, json={"prompt": question}, timeout=30)
                if response.status_code == 200:
                    model_answer = response.json().get("response", "")
                else:
                    model_answer = f"Error {response.status_code}"
            except Exception as e:
                model_answer = f"Request failed: {e}"

            grade = check_answer(row["Answer"], model_answer)
            row["My Answer"] = model_answer
            row["Grade"] = grade
            writer.writerow(row)

            if idx <= 15:
                grades_easy.append(grade)
            elif idx <= 30:
                grades_hard.append(grade)
            else:
                grades_random.append(grade)

    if grades_easy:
        print("Mean score (easy questions):", statistics.mean(grades_easy))
    if grades_hard:
        print("Mean score (hard questions):", statistics.mean(grades_hard))
    if grades_random:
        print("Mean score (random questions):", statistics.mean(grades_random))
if __name__ == "__main__":
    main()
