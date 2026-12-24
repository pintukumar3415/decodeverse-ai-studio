# DecodeVerse Reel Studio

The studio animates four-scene scripts for @gymgyaan.in and @bodydecode.hindi.
The two templates illustrate push-ups and kidney filtration. Adapt the artwork
before using a different topic. Videos are silent 720 × 1280 H.264 at 30 fps.

## Review previews

Open Actions → Reel previews, select a successful run and download reel-previews.
Draft queue edits on main trigger a render. Artifacts expire in seven days.
For optional AI rewriting, add OPENAI_API_KEY to Actions secrets and manually
run Reel previews on main with AI enabled. This sends only the scene text
from up to two unapproved entries to the OpenAI API and may incur charges.
Review the resulting draft JSON and MP4. Copy only the chosen scenes into
queue.json and review the regenerated preview. Drafts never approve themselves.
The AI rewrites copy. The visuals are drawn by Python and encoded by FFmpeg.

## Quick start (no external calls)
Install Python 3.11+, Pillow, FFmpeg and DejaVu Sans. Run these commands in the repository folder.

    python -m pip install Pillow\n    python reels.py
    python -m unittest discover -s tests -v
    python studio.py preview --account gym --date 2026-12-25

The sample entries intentionally have no media URL or approval. No post is eligible yet.

## 1. Meta authorization
1. Open https://developers.facebook.com/apps/ and sign into your own account. You may need to register as a developer.
2. Create an app with an Instagram API use case. Choose API setup with Unified Login and an Instagram Login Compatible configuration under the business portfolio.
3. Follow the app dashboard's current testing/account authorization steps for both professional Instagram profiles. If additional tester roles or app review are requested, complete them first.
4. Grant only the permissions necessary for reading the identity and publishing: see the current Meta dashboard and docs (instagram_basic and instagram_content_publish for Unified Login; review any additional mandatory permissions in Meta's configuration).
5. Retrieve each account's Instagram professional user ID and authorized test access token from the Unified Login dashboard. Never send access tokens, passwords, or OTPs in chat or put them in Git.
6. The publisher uses graph.facebook.com and defaults to v27.0, as documented for Unified Login; override IG_API_VERSION if required by your dashboard. Tokens may expire and require renewal; this starter fails closed on API errors and does not yet refresh tokens automatically.

Official docs:
https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-unified-login/get-started
https://developers.facebook.com/documentation/instagram-platform/content-publishing

## 2. Private GitHub repository and credentials
Create a new **private** repository e.g. decodeverse-ai-content-studio, and upload this project's files (including the hidden .github folder).
Do not use your existing Placement AI repository. Open Settings > Secrets and variables > Actions.
Create four repository secrets:

- GYM_IG_TOKEN
- GYM_IG_USER_ID
- BODY_IG_TOKEN
- BODY_IG_USER_ID

Optionally create repository variable IG_API_VERSION (format vNN.0); the code defaults to v27.0 when it is absent or empty.
Create ENABLE_LIVE_PUBLISHING with value false. Do not enable it until the read-only identity test and an approved test Reel are ready.

The workflow uses repository write access only to persist a non-secret publication ledger. Check branch rules allow the bot's state commit and push. If branch rules prohibit it, do not weaken branch protection blindly; use another durable store instead. The repository should remain private. Do not store signed secret URLs or private media in the queue. The MP4s must be intended for publication.

Go to Actions > DecodeVerse publishing > Run workflow, choose mode check and account gym, then body. The check verifies account ID and username without publishing. If it fails, stop and correct credentials/permissions. If live posting is not yet supported by your app access level, complete the requested Meta review.

## 3. Prepare a reel queue
One approved queue item per account per local date. For each video:
- Provide finalized 9:16 MP4, H.264 and AAC. Confirm Meta's current video specifications.
- Host finished video on a public HTTPS URL which Meta can retrieve without login and leave it available through processing. Do not expose private assets. Choose legal/authorized hosting; bandwidth/storage may cost money.
- Use a unique ID, exact account key (gym or body), IST calendar date and title.
- Write caption (max 2,200 characters) and cite trustworthy factual sources. Gym BodyDecode topics involving medical claims should receive qualified review where needed. Avoid diagnoses, cures, harmful diets and claims not supported by evidence.
- Confirm commercial usage rights for visuals, voice and music. Apply synthetic-media labels/disclosures when required.
- Only then set approved and licensed_media to true. This program treats human-reviewed flags as an authorization assertion; it does not independently verify sources, quality, rights or safety.
- Commit queue.json before the scheduled windows.

The schedule is 7 AM IST (gym) and 7 PM IST (body); GitHub Actions may start late. The worker skips if delayed outside the 2-hour window. If no approved media exists, it skips without publishing. A month of daily items must actually be prepared to get daily posts.
Run preview before activating.

## 4. Live test and ongoing publishing
After verifying the correct profiles and completed reel, set ENABLE_LIVE_PUBLISHING=true in repository Variables.
For a test, schedule a reviewed item for the current date and run workflow in schedule mode during the relevant 2-hour window, or allow the next scheduled run.
The program checks identity, persists claim, creates REELS container, polls status, persists publishing state, then publishes once. It records confirmed media ID. If a request is ambiguous, it blocks additional attempts for that date/account and ID. Review state and actual Instagram profile before any explicit reconciliation. Do not clear an uncertain entry blindly. Do not run two instances against the same state; the workflow serializes runs.

To pause, set ENABLE_LIVE_PUBLISHING=false and disable workflow if desired. If a live run is already underway, the setting does not cancel that run; monitor it and avoid duplicate launches. Never force-push over the ledger. GitHub may disable inactive scheduled workflows or impose usage limits; check the Actions history.

## Next phase — not implemented
Trend research, verified scripts, cinematographic footage selection and editing, Hinglish narration, subtitle/cover rendering, asset hosting, approval workflow and analytics. These require provider accounts/keys and completion of the live publishing test. For medical content use a batch editorial review rather than silently posting unverified generated advice. An API with free usage quota is not a guarantee of 60 free cinematic videos monthly. There is no third-party publishing subscription required by this starter, but compute, storage, media and TTS services may incur charges.

## Tests
Sixteen offline unit tests cover dry-run isolation, validation, duplicate protection, mocked publishing and uncertain outcomes. They do not establish that Meta will accept actual credentials/media. No real post has been sent.
