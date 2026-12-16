# Château de Gudanes: how to recover the website and its data

This guide is for whoever looks after the house if Ben cannot. You do not need to do anything while the site is working: it runs and backs itself up on its own. Keep this email somewhere you can find it, and give it to any developer you ask for help.

Never put a password or secret key into an email, this one included.

## 1. What there is, and where it lives

- **The program.** The website, the staff system, bookings, the till and the accounts are all one program. Every version of it is kept on GitHub at github.com/benwaters1/CDG1, on the `main` branch.
- **Where it runs.** On Railway (railway.app), in the project called **CDG1**. Whatever is on `main` is what the live site runs.
- **The data.** Bookings, guests, staff, accounts, documents and photographs are not on GitHub. They live on Railway's disk (the "volume"), in the folder `/data`.
- **The copies of the data.**
  - Every night a copy of the database goes to OneDrive, into the folder **Gudanes backups** in Ben's OneDrive (benw@chateaugudanes.com).
    - `Database/` holds one zip a night, named `gudanes-database-YYYY-MM-DD.zip`. **Each one is deleted after 30 days.**
    - `Files/` holds the documents and photographs. It is brought up to date every hour.
  - A zipped backup is also emailed on a schedule to the house's technical email address.
- **The secret keys.** Payments, website email and the lock on the Vault all use secret keys. They are kept in Railway, under CDG1 → Variables. They are **not** on GitHub and **not** in the backups.
  - The most important is `VAULT_ENCRYPTION_KEY`. Without it, nobody can read the passwords and bank details stored in the Vault, in any backup.

## 2. The accounts you will need

Get into these through Ben's password manager, or through whoever administers the house's Microsoft 365. Never send the passwords by email.

- **Microsoft 365 admin for chateaugudanes.com.** You need it to reach Ben's OneDrive (the backups) and the mailboxes.
- **GitHub**, account `benwaters1`.
- **Railway.** It signs in with the GitHub account.
- **The domain chateaugudanes.com**, registered with Crazy Domains. DEPLOY.md on GitHub says where its DNS records are kept.
- **Stripe** (card payments) and **Resend** (the website's email).

These bills must keep being paid, or something stops:

- Railway: the site stops.
- Microsoft 365: the email and the backups stop.
- The domain and its email product: the web address and the email stop.

## 3. If the site is down

1. Open Railway → CDG1 → **Deployments** and look at the newest one. **View logs** shows what went wrong.
2. Press **Redeploy** on the last one that worked.
3. If a deploy is stuck at **Migrate volumes**, press **Deploy** on the project canvas. A change waiting there is holding the disk.
4. If it is still down, give a developer this guide and DEPLOY.md from GitHub.

## 4. If data is lost or damaged

You need a developer for the upload step, because files go onto Railway's disk with Railway's own tools. It is about half an hour's work for someone technical. Stop the app first.

1. In OneDrive, open Gudanes backups → `Database` and download the night **before** the problem. Copies older than 30 days are deleted, so do this within the month. If in doubt, download one now and keep it somewhere safe.
2. Unzip it. `gudanes_hr.db` goes back to `/data/gudanes_hr.db` on the Railway volume.
3. Put the folders from Gudanes backups → `Files` back beside it in `/data`. They are `uploads`, `room_photos`, `occasion_files` and `mirrored`.
4. Start the app. Sign in, and check that recent bookings and guests are there.

## 5. If Railway is gone entirely: rebuilding from nothing

1. Make a new Railway project: **Deploy from GitHub repo** → `benwaters1/CDG1`, branch `main`.
2. Add a volume, mounted at `/data`.
3. Add the variables:
   - `GUDANES_DB_PATH` = `/data/gudanes_hr.db`.
   - Every other variable the old project had, from the copy kept outside Railway. The Vault key matters most.
   - `FLASK_SECRET_KEY` can be a new random value. Everyone will simply sign in again.
4. Restore the data as in section 4.
5. Point www.chateaugudanes.com at the new Railway address. DEPLOY.md explains how, under "Go live: the short version" and "Where the DNS actually is".

The full technical detail is in DEPLOY.md, in the GitHub repository. See "Go live: the short version" and "The nightly copy to OneDrive".

## Please do not

- Delete the **Gudanes backups** folder, or anything in it.
- Share this guide outside the house.
- Paste a key or password into an email or a chat.
