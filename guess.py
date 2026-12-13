import random
import os
import json

HIGH_SCORE_FILE = os.path.join(os.path.dirname(__file__), "highscore.json")

def load_high_score():
    try:
        with open(HIGH_SCORE_FILE, "r") as f:
            return json.load(f).get("high_score", 0)
    except (FileNotFoundError, json.JSONDecodeError):
        return 0

def save_high_score(score):
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            json.dump({"high_score": score}, f)
    except Exception:
        pass

def play_game(max_range=100, max_attempts=10):
    number = random.randint(1, max_range)
    high_score = load_high_score()
    attempts = 0

    print(f"\n{'='*40}")
    print(f"Guess the number! Range: 1-{max_range}")
    print(f"Attempts: {max_attempts} | High score: {high_score} guesses")
    print(f"{'='*40}\n")

    while attempts < max_attempts:
        try:
            guess = int(input(f"Guess #{attempts+1}/{max_attempts}: "))
        except ValueError:
            print("Please enter a valid number.")
            continue

        attempts += 1

        if guess == number:
            print(f"Correct! You guessed it in {attempts} attempt(s)!")
            if attempts < high_score or high_score == 0:
                save_high_score(attempts)
                print(f"New high score! 🏆")
            return True
        elif guess < number:
            print("Too low!")
        else:
            print("Too high!")

    print(f"Game over! The number was {number}.")
    return False

def main():
    print("=== Number Guessing Game ===\n")
    print("1. Easy (1-50, 10 attempts)")
    print("2. Medium (1-100, 10 attempts) ← default")
    print("3. Hard (1-200, 15 attempts)")
    print("4. Custom range/attempts")

    choice = input("\nSelect difficulty (1-4): ").strip()

    if choice == "1":
        play_game(max_range=50, max_attempts=10)
    elif choice == "2":
        play_game(max_range=100, max_attempts=10)
    elif choice == "3":
        play_game(max_range=200, max_attempts=15)
    elif choice == "4":
        try:
            r = int(input("Max range: "))
            a = int(input("Max attempts: "))
            play_game(max_range=r, max_attempts=a)
        except ValueError:
            print("Invalid input, playing medium difficulty.")
            play_game()
    else:
        play_game()

    if input("\nPlay again? (y/n): ").lower().startswith("y"):
        main()

if __name__ == "__main__":
    main()