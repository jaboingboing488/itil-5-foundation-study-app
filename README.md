# ITIL 5 Foundation Study App

A free study app for the ITIL 5 Foundation exam. It gives you one next step at a time, grades every card and question itself, and moves you on only at 100% on each module quiz.

**Live:** https://jaboingboing488.github.io/itil-5-foundation-study-app/
![desktop dark module](docs/img/desktop_dark_module.png)
![desktop light](docs/img/desktop_light.png)
![home dark](docs/img/home_dark.png)
![home light](docs/img/home_light.png)
![home phone](docs/img/home_phone.png)
![phone quiz](docs/img/phone_quiz.png)

## How it works
- **One next step.** The Today screen always shows the single thing to do: due reviews, then the lesson, the cards, the module quiz, and finally practice exams.
- **Graded by the app.** Cards ask you to pick the term for a meaning; quizzes are scored for you. Nothing relies on self-assessment.
- **A pass means 100%.** A module counts as passed only at 100% on its quiz. Each retake draws questions you have not seen yet.
- **Ready means three in a row.** Practice exams follow the real format (40 questions, 60 minutes) and unlock readiness after three results at the target score in a row.
- **Light and dark, phone and desktop,** keyboard and screen reader friendly, and it works offline once opened.

## What is in it
6 modules, 107 cards and 201 questions. Every card and question shows where it comes from: a syllabus criterion, a glossary entry, or "Independent wording" (69 of 308 items).

## How the content is checked
`python course.py check itil5-foundation` runs these gates; the build stops if any fails:
- every source reference exists in the source text (the source files are not published);
- no run of 8 or more words is copied from a source;
- no repeated question wording, four distinct options, no "all of the above", no answers that give themselves away by length;
- every module has enough questions that a pass cannot come from remembering one set.

## Build and test
```
python course.py build itil5-foundation
cd tests && npm install && npm test
```
The repository runs the tests on every push. The app is a single HTML file with no dependencies and no tracking; progress is stored in your own browser.

This is an independent study aid. It is not affiliated with, endorsed by or sponsored by PeopleCert or the owners of the ITIL name. ITIL is a registered trademark of its owner. The lessons, definitions and questions are written in original wording from the published syllabus and glossary and are not a substitute for them. Check the current syllabus before you sit the exam.
