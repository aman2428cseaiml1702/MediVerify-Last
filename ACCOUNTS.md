# Accounts and saved reports

Open **Create an account**, enter an email address and a new password, then sign in. The public demo account keeps only temporary session history. Local registration accepts an email as a login name without verifying mailbox ownership.

For personal accounts the save checkbox is enabled at sign-in. Turn it off before submitting a private query. The current session shows up to 20 reports, including temporary ones. On a new sign-in the latest 20 saved reports load. Select a report to restore its original claim, mode, scores, evidence links, summary, AI answer when available and follow-up evidence. Refresh evidence runs a fresh verification and creates a separate report. Follow-up chat transcripts, workflow caches and API credentials are excluded from saved reports.

Delete this search removes the selected report. Clear history asks for confirmation before removing the signed-in account's history. Sign out clears the current screen and session data. A report already loaded in another open tab can remain there until sign-out.

## Local storage

The default database is private/accounts.sqlite3 under the project root. Set MEDVERIFY_DB to an absolute file path to choose a different database. Keep the directory private to the server account. Passwords use scrypt with individual salts. Reports contain readable claim and evidence data. Restrict access to backups and use encrypted storage.

## Hosted accounts with Supabase

1. Create a Supabase project. In Authentication, enable email and password, turn on email confirmation, and set the Site URL to your deployed app's HTTPS address.
2. Run supabase.sql in the SQL Editor. The table uses row-level security and keeps the latest 20 saved reports per user.
3. Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in the hosting environment or the local .env file. Use the project URL and publishable key. Keep the service-role key out of the app.
4. Restart the app. Register, confirm the email, sign in and save a claim. Verify that a second account has its own empty history. If an access token expires, sign out and sign back in.

When configured, Supabase Auth manages identities and Postgres stores reports. Switching storage creates a separate account collection. Existing local records stay on the original machine. Use Supabase on hosts with ephemeral filesystems. Use HTTPS for public deployments. The signup page displays the active storage location.
