/** Strictly Non-UPL Plain-Language Texas Legal Subject Education Catalog.
 * Provides neutral educational summaries of published Texas civil claims & defenses
 * (definitions, public Texas Pattern Jury Charge / statutory elements, neutral examples of proof)
 * for the `📖 Learn` button on Claim Element rows. Never evaluates user facts or advises strategy.
 */

export interface TexasSubjectEduPayload {
  key: string;
  subjectTitle: string;
  authority: string;
  plainDefinition: string;
  elements: string[];
  typicalProofExamples: string[];
  watchOut: string;
}

const SUBJECT_CATALOG: Array<{ match: RegExp; entry: TexasSubjectEduPayload }> = [
  {
    match: /\bconversion\b/i,
    entry: {
      key: 'conversion',
      subjectTitle: 'Conversion (Wrongful Control of Personal Property)',
      authority: 'Texas Common Law · Texas Pattern Jury Charges (Business / Tort) & Tex. Civ. Prac. & Rem. Code § 16.003 (2-year limitations)',
      plainDefinition:
        'In Texas civil law, conversion generally refers to someone wrongfully taking, keeping, selling, or exercising control over another person’s personal property (not real estate) in a way that denies or is inconsistent with the owner’s rights.',
      elements: [
        'Ownership or Right to Possession: The plaintiff owned, had legal possession of, or was entitled to immediate possession of specific personal property.',
        'Wrongful Dominion or Control: The defendant unlawfully and without authorization assumed and exercised dominion and control over the property to the exclusion of, or inconsistent with, the plaintiff’s rights.',
        'Demand & Refusal (When Initial Possession Was Lawful): If the defendant originally came into possession lawfully (for example, under a repair, loan, or bailment), Texas courts generally require proof that the plaintiff demanded return and the defendant refused (unless the defendant already disposed of or clearly repudiated ownership).',
        'Injury / Damages: The plaintiff suffered injury (typically fair market value of the property at the time and place of conversion, or return of the property plus loss-of-use damages where permitted).',
      ],
      typicalProofExamples: [
        'Receipts, titles, invoices, or photos showing ownership and condition/value of the property',
        'Written demand letters, texts, or emails requesting return and any refusal or non-response',
        'Repair orders, drop-off logs, or witness testimony showing who held the property and what happened to it',
      ],
      watchOut:
        'General Texas educational info only: Texas applies a 2-year statute of limitations to conversion claims (Tex. Civ. Prac. & Rem. Code § 16.003), and conversion generally applies to tangible personal property rather than a simple unpaid debt.',
    },
  },
  {
    match: /\b(dtpa|deceptive\s*trade|17\.46|17\.50)\b/i,
    entry: {
      key: 'dtpa',
      subjectTitle: 'Texas Deceptive Trade Practices Act (DTPA)',
      authority: 'Tex. Bus. & Com. Code Ch. 17 (§§ 17.45, 17.46(b), 17.50, 17.505)',
      plainDefinition:
        'The Texas DTPA is a Texas consumer-protection statute covering false, misleading, or deceptive business acts, breaches of express/implied warranties, or unconscionable actions in consumer transactions for goods or services.',
      elements: [
        'Consumer Status (§ 17.45(4)): The plaintiff sought or acquired goods or services by purchase or lease (subject to statutory asset/exemption limits).',
        'Actionable Conduct (§ 17.50): The defendant committed a "laundry-list" false/misleading/deceptive act (§ 17.46(b)), breached an express or implied warranty, or engaged in an unconscionable action.',
        'Reliance & Producing Cause: For § 17.46(b) laundry-list acts, the plaintiff relied on the act to their detriment, and the conduct was a producing cause of economic or mental-anguish damages.',
        '60-Day Pre-Suit Written Notice (§ 17.505): Before filing suit, Texas law requires sending written notice at least 60 days ahead detailing the specific complaint and economic damages/expenses (with narrow statutory exceptions like imminent limitations).',
      ],
      typicalProofExamples: [
        'Copy of the 60-day written DTPA notice letter plus certified mail / delivery proof',
        'Advertisements, written quotes, invoices, warranties, texts, or emails showing what was promised vs. delivered',
        'Payment receipts, repair estimates, or third-party inspection reports documenting economic loss',
      ],
      watchOut:
        'General Texas educational info only: Missing the 60-day notice under § 17.505 can trigger an automatic 60-day abatement if the defendant timely objects, and DTPA claims generally carry a 2-year limitations clock (§ 17.565).',
    },
  },
  {
    match: /\b(breach\s+of\s+contract|contract\s+breach|broken\s+agreement)\b/i,
    entry: {
      key: 'breach_of_contract',
      subjectTitle: 'Breach of Contract (Texas Civil)',
      authority: 'Texas Common Law · Texas Pattern Jury Charges (Business Ch. 101) & Tex. Civ. Prac. & Rem. Code § 16.004 / § 16.051 (4-year limitations)',
      plainDefinition:
        'A Texas breach of contract claim arises when a valid agreement existed between the parties, one side performed (or was excused), the other side failed to do what the agreement required, and that failure caused measurable financial loss.',
      elements: [
        'Valid Contract: Offer, acceptance, mutual meeting of the minds, consideration (value exchanged), and execution/delivery with intent to be bound.',
        'Performance or Tendered Performance: The plaintiff performed, tendered performance, or was legally excused from performing their own obligations.',
        'Breach: The defendant failed to perform a material promise required by the contract.',
        'Damages Caused by the Breach: The plaintiff sustained actual financial damages resulting from the breach.',
      ],
      typicalProofExamples: [
        'Signed contract, written estimate, work order, or text/email chain confirming the agreed terms',
        'Bank statements, Zelle/Venmo/check receipts showing your payment or performance',
        'Photos, messages, or replacement invoices showing incomplete/failed performance and financial loss',
      ],
      watchOut:
        'General Texas educational info only: Certain Texas contracts (like real estate sales or agreements lasting over 1 year) fall under the Statute of Frauds (Tex. Bus. & Com. Code § 26.01) and generally must be in writing.',
    },
  },
  {
    match: /\b(fraud|misrepresentation|fraudulent\s+inducement)\b/i,
    entry: {
      key: 'fraud',
      subjectTitle: 'Common-Law Fraud / Misrepresentation',
      authority: 'Texas Common Law · Texas Pattern Jury Charges (Business Ch. 105) & Tex. Civ. Prac. & Rem. Code § 16.004 (4-year limitations)',
      plainDefinition:
        'In Texas, common-law fraud generally involves a knowingly false (or reckless) material representation made to get someone to act, where the other person actually and justifiably relied on it and suffered injury.',
      elements: [
        'Material Representation: The defendant made a representation of a material fact (not mere sales puffery or opinion).',
        'Falsity: The representation was false when made.',
        'Knowledge or Recklessness (Scienter): The defendant knew it was false or made it recklessly as a positive assertion without knowledge of its truth.',
        'Intent to Induce Reliance: The defendant intended for the plaintiff to act upon the representation.',
        'Actual & Justifiable Reliance + Injury: The plaintiff actually and justifiably relied on the statement and suffered injury as a result.',
      ],
      typicalProofExamples: [
        'Exact dated messages, emails, ads, or written statements showing what was represented',
        'Objective records (photos, inspection reports, receipts, logs) contradicting the representation',
        'Timeline proof showing you paid or signed *after* and *because of* that statement',
      ],
      watchOut:
        'General Texas educational info only: A broken promise alone is normally breach of contract rather than fraud unless evidence shows the promisor had no intention of performing at the exact time the promise was made.',
    },
  },
  {
    match: /\b(bailment|bailee)\b/i,
    entry: {
      key: 'bailment',
      subjectTitle: 'Bailment (Property Entrusted to Another)',
      authority: 'Texas Common Law · Texas Civil Bailment Standards',
      plainDefinition:
        'A bailment occurs when you temporarily hand over personal property (like a vehicle, equipment, or goods) to another person or business for a specific purpose (such as repair, storage, or transport) with the understanding it will be returned.',
      elements: [
        'Delivery of Personal Property: Personal property was delivered to the defendant (bailee) for a specific purpose.',
        'Acceptance by Bailee: The defendant accepted possession and control of the property.',
        'Agreement to Return: There was an express or implied agreement to return the property (or handle it as directed) once the purpose finished.',
        'Failure to Return or Damage: The property was lost, damaged, or not returned in the agreed condition, causing damages.',
      ],
      typicalProofExamples: [
        'Drop-off receipts, work orders, storage agreements, or check-in texts/photos',
        'Before-and-after photos or inspection sheets documenting condition at drop-off',
        'Written communications requesting pickup/return and any repair or valuation estimates',
      ],
      watchOut:
        'General Texas educational info only: Courts look closely at whether the bailment was for mutual benefit (like paid repair/storage) vs. gratuitous, which affects the standard of care expected.',
    },
  },
  {
    match: /\b(negligence|property\s+damage|careless)\b/i,
    entry: {
      key: 'negligence',
      subjectTitle: 'Negligence / Property Damage',
      authority: 'Texas Common Law · Texas Pattern Jury Charges (General Negligence) & Tex. Civ. Prac. & Rem. Code § 16.003 (2-year limitations)',
      plainDefinition:
        'Negligence in Texas civil law means failing to use ordinary care — doing what a reasonably prudent person would not do (or failing to do what they would do) under similar circumstances — causing foreseeable harm.',
      elements: [
        'Legal Duty: The defendant owed a legal duty of ordinary care to the plaintiff.',
        'Breach of Duty: The defendant breached that duty by acting or failing to act with ordinary care.',
        'Proximate Cause: The breach was both a cause-in-fact and a foreseeable cause of the harm.',
        'Damages: The plaintiff suffered actual injury or property damage.',
      ],
      typicalProofExamples: [
        'Photos, video, or independent inspection/repair reports showing the damage and its cause',
        'Incident reports, witness statements, or contemporaneous texts/emails',
        'Paid repair bills, itemized estimates, or fair-market-value records',
      ],
      watchOut:
        'General Texas educational info only: Texas follows proportionate responsibility (Tex. Civ. Prac. & Rem. Code Ch. 33) — if a plaintiff is found more than 50% responsible, recovery is barred.',
    },
  },
  {
    match: /\b(unjust\s+enrichment|quantum\s+meruit|money\s+had\s+and\s+received)\b/i,
    entry: {
      key: 'unjust_enrichment',
      subjectTitle: 'Unjust Enrichment / Money Had & Received / Quantum Meruit',
      authority: 'Texas Equitable Remedies · Tex. Civ. Prac. & Rem. Code § 16.003 (2-year limitations)',
      plainDefinition:
        'Equitable doctrines in Texas aimed at preventing one person from unfairly keeping money, property, or the value of services that in equity and good conscience belong to another when no express contract governs the exact issue.',
      elements: [
        'Benefit Conferred / Money Held: The defendant obtained a measurable benefit (or holds money) belonging to the plaintiff.',
        'Unjust Retention: Retaining that benefit or money without paying or returning it would be unjust (e.g., obtained by fraud, duress, mistake, or unearned retention).',
        'Reasonable Value / Amount: Proof of the exact dollar amount held or the reasonable value of the benefit/services provided.',
      ],
      typicalProofExamples: [
        'Payment records, bank transfers, cancelled checks, or receipts showing money paid',
        'Proof that the promised work/goods were never delivered or were retained unfairly',
        'Communications documenting the payment and refund request',
      ],
      watchOut:
        'General Texas educational info only: In Texas, equitable claims like unjust enrichment generally cannot override a valid, express contract covering the exact same subject matter — though parties often plead them in the alternative (TRCP 48).',
    },
  },
  {
    match: /\b(warranty|implied\s+warranty|express\s+warranty|good\s+and\s+workmanlike)\b/i,
    entry: {
      key: 'warranty',
      subjectTitle: 'Breach of Express or Implied Warranty',
      authority: 'Tex. Bus. & Com. Code §§ 2.313–2.315 & Texas Common Law (Good & Workmanlike Repair)',
      plainDefinition:
        'Covers situations where a seller or service provider made a specific factual promise about goods/services (express warranty) or failed to perform repair/modification services in a good and workmanlike manner (Texas implied warranty).',
      elements: [
        'Warranty Existed: The defendant sold goods or performed repair/modification services carrying an express promise or a Texas implied warranty.',
        'Breach of Warranty: The goods or repair services failed to meet the promised standard or the standard of a generally proficient provider.',
        'Notice & Opportunity (Where Required): The plaintiff notified the defendant of the breach within a reasonable time (Tex. Bus. & Com. Code § 2.607 for goods).',
        'Injury / Damages: The breach caused measurable economic damages.',
      ],
      typicalProofExamples: [
        'Written warranty, invoice, or messages stating the promise or guarantee',
        'Independent diagnostic/inspection report or photos documenting the defective work/product',
        'Messages or letters notifying the seller/shop of the defect and repair/replacement costs',
      ],
      watchOut:
        'General Texas educational info only: Under Texas law, express warranties and the implied warranty of good and workmanlike repair of tangible goods can also overlap with DTPA § 17.50(a)(2) remedies.',
    },
  },
];

export function getTexasSubjectEdu(rawSubject: string): TexasSubjectEduPayload {
  const clean = String(rawSubject || '').replace(/^Verify Claim Element:\s*/i, '').trim() || 'Texas Civil Claim';
  for (const row of SUBJECT_CATALOG) {
    if (row.match.test(clean)) {
      return row.entry;
    }
  }
  return {
    key: clean.toLowerCase().replace(/[^a-z0-9]+/g, '_'),
    subjectTitle: clean,
    authority: 'Texas Rules of Civil Procedure (TRCP 47) & Texas Pattern Jury Charges (Public Reference)',
    plainDefinition: `"${clean}" is a claim or issue you listed from your intake facts. In Texas civil courts, every pleaded cause of action has specific factual elements that a claimant must support with admissible proof at trial.`,
    elements: [
      'Fair Notice Pleading (TRCP 47): State a short, plain factual summary giving the opposing party fair notice of the claim and relief sought.',
      'Published Legal Elements: Check the Texas Pattern Jury Charges or governing Texas statute in the Law Library for the exact elements required for this subject.',
      'Causation & Damages: Connect the opposing party’s conduct to concrete, documented harm or relief requested.',
    ],
    typicalProofExamples: [
      'Dated written contracts, receipts, invoices, or official records sealed in your Wall Safe',
      'Authenticated messages, emails, photos, or recordings anchored on your Timeline',
      'Witnesses with direct personal knowledge listed in your Witness Directory',
    ],
    watchOut:
      'General Texas educational info only: CourtForge does not verify whether your facts satisfy any legal claim or recommend which claims to file. Use the Law Library to review public Texas statutes and rules.',
  };
}
