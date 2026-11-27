# Flatmate House

A compact, responsive household task manager with a Python standard-library API and SQLite database. No npm install is required.

## Run locally

1. Install Python 3.10 or newer.
2. From this folder, run `python server.py`.
3. Open `http://localhost:8000`.

The first run creates `flatmates.db`, adds Alam, Monu, and Ankit, seeds a six-week schedule (including a rotating lunch each day), and stores all changes in SQLite. Keep the database file to retain your household data. Back it up regularly.

## Current implementation

- Dashboard with today's schedule, completion tracking, workload counts, and upcoming tasks.
- Calendar month view and date navigation.
- Add, edit, complete, and delete tasks; add and edit members; category and priority selection.
- Fairness view and a weighted rotation action. Rotation changes only open assignments from the selected date; completed tasks are kept.
- Responsive layout and light/dark theme toggle.
- SQLite foreign keys and a persistent server-side database.

## Deploy as a link (Render)

`render.yaml` sets up a paid Render web service with a persistent disk for SQLite and a password gate. Render gives the service an `onrender.com` URL that you can open and share with your flatmates. The current app uses one shared household password; everyone with it can manage all tasks and members.

1. Create a private GitHub repository and push this folder to its `main` branch. Do not add `flatmates.db` (it is ignored); the deployed service will create a fresh database with the starter household.
2. Sign in to Render and choose **New → Blueprint**. Connect that GitHub repository and let Render read `render.yaml`.
3. Set the requested `FLATMATE_ADMIN_PASSWORD` to a long, unique password in the Render setup prompt. Save it in a password manager and share it only with your household.
4. Review the service plan and disk costs before creating the service. A persistent disk is required so task changes survive deploys and restarts. Render free web services do not support persistent disks; its paid web services are listed from $7/month and disk storage may add cost. [Render free service limits](https://render.com/docs/free), [persistent disks](https://render.com/docs/disks), [Blueprint deploys](https://render.com/docs/blueprint-spec).
5. Wait for the deploy to finish. Copy the service URL shown in Render and open it. Enter the household password. Share that URL and password with flatmates.
6. To publish updates later, commit and push to `main`; Render will redeploy automatically.

The initial deployed SQLite database starts fresh. To migrate existing local data, copy the local `flatmates.db` to the Render disk using a secure, supported deployment method before inviting users.

## Remaining features

This build does not yet send email, schedule reminders, export data, support recurring-task rules, or provide individual member accounts/roles. The password is shared by the household. Automated email needs a verified sender/domain, an email provider API key, delivery handling and a scheduled server job; none are configured. Do not reuse a personal password.

The required external setup for the requested email feature would be a verified Resend account (or equivalent), `RESEND_API_KEY`, a verified sender address, and a hosting scheduler configured for 07:00 `Asia/Kolkata`.
"# Flatmates" 
"# Flatmates" 
