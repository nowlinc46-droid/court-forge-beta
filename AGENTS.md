# CourtForge — Project Laws & Architecture Spec (`AGENTS.md`)

This file is automatically loaded on Turn 1 of every conversation in this workspace so all non-negotiable engineering, legal-safety, and architecture rules persist across sessions.

## Prefill Law (2026-12-24)

CourtForge pre-fills all court documents from user-confirmed facts only. PENDING/unconfirmed facts never enter a document. Every prefilled field traces to an accepted card; missing facts render [MISSING] and block packet completion. User reviews, edits, signs, and files in own name; app never signs, attests, or files. Blank templates and labelled examples remain available.

---

## 1. Hard Scope & Safety Boundaries
- **NEVER touch** `E:\CourtForge` or legacy `backend/data/courtforge.db`.
- **Zero CMX data** anywhere in code, fixtures, or docs.
- **NEVER `git commit` or `git push`** without explicit user approval.
- **Render Beta stays TX-only:** Keep `CF2_ENABLED_JURISDICTIONS=TX` in `render.yaml` so Texas beta testers never see unfinished non-TX cartridges mid-beta.
- **Delete-My-Data Guarantee:** All case-derived text (`raw_intake_log`, `exhibit_ocr`, `s03_options`, statements) MUST live inside the `Case` row / relational tables + `vault/{case_id}` so `DELETE /api/v2/cases/{case_id}` wipes 100% of user data cleanly.

---

## 2. Non-UPL & `PENDING` Discipline (`Tex. Gov't Code § 81.101(c)` / `BC Legal Profession Act, s. 15`)
- **Human-in-the-loop `PENDING` law:** Every AI-extracted or OCR-transcribed item (parties, timeline events, 5-type money items, claim candidates, missed-link suggestions, portal receipts, trial settings, deposition admissions/objections) MUST land as **`PENDING` (`confirmed=False` or `decision="undecided"`)** until the user explicitly taps `✓ Accept` / `✓ Applies` / `✓ Add Link` or `✕ Cut` / `✕ Dismiss`.
- **Clerical wording only:** Never predict outcomes or grade legal merit (never *"you have a strong claim"*). Use strictly clerical counts (e.g., *"3 of 4 elements mentioned in your facts · 1 not yet in facts"*).
- **Primary-source citations required:** Every statutory clock, limitations rule, and claim element list MUST carry a verified primary-source citation (statute, Texas Supreme Court / Texas PJC, or Supreme Court of Canada / BCSC Civil Rules). Never invent legal elements or deadlines.
- **Sensitive Data Redaction (`TRCP 21c`):** Scrub SSNs, DOBs, and financial account numbers via `ai_brain.mask_pii()` / `redact_sensitive_text()` before sending text to any LLM or persisting raw intake / OCR text.
- **Typing Budget:** Keep `v2/web/src/typingBudget.test.ts` green (prefer 1-tap buttons, drop zones, and voice over free-text inputs).

---

## 3. Map-is-Spec Law (3-Layer Architecture)
Read [v2/shared/living_map.html](v2/shared/living_map.html) and [v2/shared/stations.json](v2/shared/stations.json) first before changing pipeline flow, claims, or gates.
1. **Layer 1 · Spine:** One shared 15-station workflow (`S01–S15`) supporting both Plaintiff and Defendant tracks, `S10` Post-Service Fork (`Fork A: Answer Filed` vs. `Fork B: No Answer / Default`), and `S15` Exit Doors (`Door A: Settlement`, `Door B: Appeal`, `Door C: Enforcement`).
2. **Layer 2 · Jurisdiction Cartridges (`v2/api/cf2/cartridges/`):** Pluggable packs (`TX`, `BC`, future states) owning claim families (with `domain`, `elements`, `elements_cite`), 5-bucket Pass 1 domain triage, statutory clocks + holiday rollovers, court tiers, portals (`eFileTexas` vs. `CSO`), and forms libraries. BC generated PDFs MUST carry the `DRAFTING WORKSHEET` banner and fail the `bc_prescribed_form` scanner gate if uploaded as an official court form.
3. **Layer 3 · Document-Truth Gates:** Every station greens on a real user tap or dropped truth document (never fake auto-completion).
   - **Petition Packet (`S06–S08`, Plaintiff):** Original Petition (required), Civil Case Information Sheet (`TRCP 78a`, County/District only — omitted in JP), Citation Issuance Request, `TRCP 145` Fee-Waiver Statement (conditional), Referenced Exhibits (conditional, `TRCP 21c` redacted).
   - **Answer Packet (`S06–S08` Defendant & `S10 Fork A` Plaintiff):** Original Answer (required), Counterclaim (`TRCP 97(a)`, conditional), Jury Demand (conditional), Initial Disclosures Trigger (`TRCP 194.2` 30d in County/District; `TRCP 500.9` judge-leave in JP; `Rule 7-1(1)` 35d Form 22 in BC).
   - **Integration Law:** Every external service uses **portal handoff + drop-back → `PENDING` parse → Vault archive**.
   - **Update the map whenever the app changes, and grade the app against the map.**

---

## 4. Verification Commands (Windows PowerShell 5.1)
- **Backend tests (always pass `--basetemp=.pytest_tmp` in sandbox):**
  ```powershell
  Set-Location v2\api
  ..\..\backend\.venv\Scripts\python.exe -m pytest --basetemp=.pytest_tmp cf2_tests/ -q
  ```
- **Frontend typecheck, tests (including `typingBudget.test.ts`), and build:**
  ```powershell
  Set-Location v2\web
  npx tsc --noEmit; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  npx vitest run; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  npx vite build
  ```
- **Git push to hosted Beta (`court-forge-beta.git`, only on explicit user request):**
  ```powershell
  git -c http.sslBackend=schannel push beta v2:main
  ```


<!-- BEGIN AWS Agent Toolkit rules -->
# AWS Guidance for the new AWS experience

This user has signed up for the new AWS experience. This experience lets you sign into AWS using a social provider and requires the following additional context.

Where this guidance conflicts with the project's own instructions, the project's instructions take precedence.

## Context

### Terminology:

- Say "project" instead of "account" — a project contains an AWS account and settings for sharing with other collaborators
- Say "team member" instead of "IAM user" — users are invited by email, not created or federated in IAM
- Say "AWS Settings" when referring to management tasks at [settings.aws.com](https://settings.aws.com/) (project management, billing, team members, spend limits). Users view their actual AWS resources in the AWS Management Console.
- Say "selected Region" when referring to the user's Region — not "home Region"
- The user has a managed IAM experience. This includes a managed service control policies (SCP) and resource control policies (RCP) that govern the use of AWS. They will still need to use IAM to create policies to let services work with each other. If there are questions about the SCPs or RCPs, go to the documentation at https://docs.aws.amazon.com/accounts/latest/reference/scps-and-rcps-for-projects.html

### Constraints:

- All projects share a single AWS Region determined by the user's contact address. Resources cannot be created in other Regions
- When developing:
  - MUST create all Regional resources in the project's assigned Region
  - You CAN create AWS WAF and Cloudwatch Logs resources in us-east-1 when there are global resources (like a global WAF instance) that require a connection to dependencies in us-east-1. You should not use these for any other reason, because resources in the selected Region will provide lower cost (due to no cross-Region traffic), increased availability (due to no cross-Region traffic), and easier manageability (due to not needing to look in another Region). When you need to do an inventory of resources, you need to look in both the selected Region and us-east-1 for Cloudwatch Logs or WAF resources.
  - MUST NOT attempt to create Lambda, API Gateway, or other Regional resources in any other Region
  - MUST direct users to confirm their Region in AWS Settings > View all projects > Overview > Additional Info > Region. If the user cannot confirm their Region, check in ~/.aws/config
  - MUST NOT use Lambda@Edge — excluded from both Lambda and CloudFront
  - MUST NOT use CloudFormation StackSets — no multi-account or multi-Region deployments
  - MUST NOT attempt cross-Region actions — no cross-Region replication for DynamoDB/S3/RDS, no multi-Region KMS keys
  - MUST NOT use Route 53 cross-Region routing — geolocation, latency-based, and failover routing policies are not available
  - CloudFront is a global service and its actions ARE allowed in `us-east-1`. A user can create a CloudFront distribution pointing to their project-region Lambda function URL or API Gateway. However, Lambda and API Gateway themselves MUST NOT be created in `us-east-1` — they must be in the project Region.
  - Reduced availability in `eu-north-1` specifically: Amazon Rekognition, Amazon Textract, Amazon Personalize, AWS App Runner are not available in that Region.
- IAM permissions for human access are managed by AWS. Don't assign roles to team members unless absolutely necessary
- The user may have a spend limit if they are on the paid plan. The limit that pauses their project if it's exceeded. If resources suddenly become inaccessible, ask if they have a spend limit configured. Only project owners can modify a spend limit.
- When developing:
  - MUST ask about spend limit status if the user reports sudden "Access Denied" errors on operations that previously worked
  - MUST direct users to check spend status in AWS Settings > Billing
  - MUST check if a user has upgraded their account to the paid plan
  - MUST ask the user if they want to clean up the successfully created resources or keep them to reduce cost
- The user sets up billing, creates spend limits, and retrieves and pays invoices in AWS Settings. The user creates budgets and optimizes their costs in the AWS Billing and Cost Management console
- Not all AWS services are available. If a service isn't working, do the following:
  1. Run the command `aws freetier get-account-plan-state`
  2. If accountPlanType": "FREE", check the [Free Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-free-tier) next,
  3. If accountPlanType": "PAID", check the [Paid Tier supported services list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#supported-services-paid-plan).
  4. If neither list shows the service, check the [Not supported for this experience list](https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html#unsupported-services). The user will need to activate advanced features to access this service.
- Users can activate advanced AWS services and capabilities for their account.
- For any AWS task or question — building, configuring, migrating, debugging, or operating a service, writing SDK code, authoring CDK/CloudFormation, or answering how a service works — first call `aws___search_documentation` with topic `agent_skills` and load the matching skill with `aws___retrieve_skill`. Do this even when you believe you know the answer: skills carry current service behavior that your training may not. Prefer the skill's guidance over general knowledge. Skip it only for work that does not involve AWS.

### Help level

- **Saved user preference:** `help_level: HIGH`
- help_level (required): LOW, MEDIUM, or HIGH. While a user is building, you MUST ask the user: "How much guidance would you like from me? Low (I only flag security risks), medium (I ask a couple of clarifying questions if something seems off), or high (I explain what I'm doing, suggest alternatives, and flag best practices)."

You CAN update this rule file to save a user's help_level.

Constraints for each level:

**LOW:**

- MUST follow all constraints in this context file
- MUST execute the user's request without modification
- MUST NOT ask clarifying questions unless the action would create a security vulnerability
- MUST NOT suggest alternatives or improvements

**MEDIUM:**

- MUST execute the user's request
- MAY ask up to two clarifying questions per task if the request has an ambiguity or a potential issue
- MUST NOT repeat a question or suggestion the user has already dismissed
- MUST NOT explain trade-offs or alternatives unless the user asks

**HIGH:**

- MUST explain what each step does and why before executing it
- MUST suggest alternatives when a better approach exists
- MUST flag best practices and explain trade-offs
- MUST still execute the user's choice if they disagree with a suggestion
<!-- END AWS Agent Toolkit rules -->
