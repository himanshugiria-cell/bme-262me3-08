# Semester II BME course portal

A static GitHub Pages course library with unit notes, lectures, revision quizzes and instructor-managed assignments.

## Publish the site

1. Keep the files at the root of main, including .nojekyll and .github/workflows/notify-assignment.yml.
2. In Settings → Pages → Build and deployment, select **Deploy from a branch**, **main**, **/ (root)**, then Save. Wait for the Pages deployment to finish.
3. Visit https://himanshugiria-cell.github.io/bme-262me3-08/ and open the Assignments tab. The initial list is empty.
4. Course title, code, semester, section, site URL and notices live in data/course-config.json. A notice takes date (YYYY-MM-DD), text and optional until, link and linkText. Use relative or HTTPS links. Notes and linked teaching materials retain their source attribution.

## Configure email

1. Enable two-step verification for the sender's Google account. In Google Account → Security → App passwords, create an app password for this portal. A managed account may require administrator approval.
2. In this repository open Settings → Secrets and variables → Actions → New repository secret. Create each of the following individually:
   - SMTP_USER — the sender Gmail address.
   - SMTP_APP_PASSWORD — the Google app password.
   - CLASS_RECIPIENTS — a single mailing-list or test address, or student addresses separated by commas, semicolons, or newlines. Confirm the group permits the sender to post.
3. Enable GitHub Actions. Under Actions → Notify class of new assignments → Run workflow, select main. The manual test sends only to SMTP_USER. Verify the inbox and the run log.
4. A normal publish compares the push base with the new commit (HEAD~1 for a single-commit publish), and emails only new IDs whose notify value is true. Edits, deletions and opt-outs are silent. A single address appears in To. Student lists are sent privately in batches of up to 50, with the sender shown in To and the addresses carried only in the SMTP envelope. Reply-To is the sender. Batch logs contain only the batch number and recipient count. Push reruns are skipped to avoid duplicate delivery after partial failures. Check the sender mailbox before following up on a failed run.

## Instructor sign-in and publishing

1. Open GitHub Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token.
2. Select the repository owner, set an expiry, choose **Only select repositories**, and select **bme-262me3-08** only.
3. Under Repository permissions grant **Contents: Read and write**. Keep the default metadata access. Generate and copy the token.
4. Open https://himanshugiria-cell.github.io/bme-262me3-08/admin.html directly. Sign in on a trusted browser. The token stays in localStorage on this Pages origin. Other projects on the same origin share its security boundary. Use Sign Out / Clear Token and revoke the token in GitHub if a device is lost.
5. Select the allotted section and save. For an assignment, enter its title and deadline in India Standard Time, choose a PDF, DOCX or ZIP, and optionally add instructions. Leave email checked to notify the class. Publish once. A unique prefix prevents same-name uploads from colliding.
6. The console uploads the file, updates the latest JSON using its GitHub SHA, then looks for the commit's notification run. If run lookup is unavailable, follow the workflow link. Email can arrive before Pages finishes deployment.
7. Remove an entry to unlist it. The uploaded file remains at its existing URL. If publishing fails after upload, retry in the same tab with the same fields to reuse the uploaded file.

Assignment records contain exactly id, title, releaseDate, dueDate, filePath, notes and notify. Dates are ISO timestamps with offsets. File paths are repository-relative under assets/assignments/. Never place tokens, app passwords or class addresses in files, commits, screenshots or issues.
