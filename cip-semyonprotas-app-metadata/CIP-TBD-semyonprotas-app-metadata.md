# CIP-XXXX: Standard Package Validation and Distribution for Daml Applications

<pre>
  CIP: ?
  Layer: Applications
  Title: Standard Package Validation and Distribution for Daml Applications
  Author:
   Semyon Protas (PixelPlex)
   Yury Korzun (PixelPlex)
   David Richards (Digital Asset)
  Status: Draft
  Type: Standards Track
  Created: 2026-02-27
  License: CC0-1.0
</pre>

## Abstract

This CIP proposes a standardized protocol for secure interaction between three parties in the Daml application ecosystem: **App Providers**, **Validator Node Providers**, and **Security Auditors**, on behalf of the **App Users** of the applications. The standard defines how App Providers publish Daml packages (.dar files) with cryptographically verifiable package metadata, how independent Security Auditors publish signed attestations of their audits, and how Validator Node Providers can discover and verify audit results before deploying third-party packages on their nodes. From this data, a Validator Node Provider computes the target vetting state of its participant for the applications its App Users want to use.

App Provider packages and audit results are published in Git repositories, and optionally as OCI artifacts. A Validator Node Provider can then rely on signed, verifiable audit results instead of auditing every package itself.

## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## Specification

This CIP proposes a standardized protocol with the following components:

1. **Package Publication Standard**: App Providers publish Daml packages with structured metadata
2. **Audit Result Publication**: Security Auditors publish audit results in Git repositories
3. **Validator Node Provider Validation Process**: How Validator Node Providers use the published data before deploying a package
4. **OCI Distribution (Optional)**: Publishing the same data as OCI artifacts

### Overview

#### Parties

- **App Provider**: An organization or individual developing Daml applications and publishing Daml packages (.dar files)
- **Validator Node Provider**: A service provider providing users with access to a Canton Network validator node hosting their parties.
- **Security Auditor**: An independent security firm or team validating the security properties of Daml packages
- **App User**: A person or organization that uses an application through parties hosted on a Validator Node Provider's node, and delegates authority to the application in the contracts it signs

#### Problem Statement

The standard serves two goals:

1. App Users can safely use the applications they want to use.
2. App Providers can roll out their applications and upgrades to a wide user base with low friction.

Validator Node Providers stand between the two. They shield App Users from deciding which packages, and which upgrades of them, to accept and from when, by setting the vetting state of their participants. The aim is a vetting state that lets App Users use as many benign applications as possible while keeping the chance of exposure to a malicious one low.

To set it efficiently, a Validator Node Provider needs:

1. From App Providers: the packages of each application, their dependencies, and the vetting state the application needs on each network.
2. From Security Auditors: signed statements of which exact package was audited, with what scope and result.
3. A way to check that both come from who they claim to come from, and to combine them with its own policy into one vetting state for its participant.

#### Security Goal

A package is safe to vet if it does not abuse the authority that App Users delegated to it in the contracts they signed: its choices do not act on a user's behalf beyond what the user agreed to. Any change to a package can add a choice that abuses an existing delegation. For this reason an audit attestation applies to exactly one package ID, and an upgrade needs a new attestation, usually a delta audit of the new sources against the previously audited ones.

#### Required Core and Extensions

Each format in this CIP has a small required core. A conforming file contains only the fields defined in its schema, and the schemas reject unknown fields at every level outside `extensions`. Any additional data goes into the optional `extensions` object, keyed by a namespace chosen by the publisher:

```json
{
  "schema_version": "1.0",
  "...": "core fields",
  "extensions": {
    "example-auditor": { "cvss": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H" }
  }
}
```

Tools validate the core and may ignore extensions they do not recognise. An extension that becomes widely used can move into the core in a later version of this CIP.

Every file carries `schema_version` in the form `<major>.<minor>`; this CIP defines version `1.0`. A minor version only adds optional fields, so a file of version `1.x` is valid against the schema of any later `1.y`. A major version may change or remove fields. The schemas check the major version; tools compare the minor version. A tool accepts the major versions it implements, and reports a file with a newer minor version than it implements as unsupported, not as valid.

### Component 1: Package Publication Standard

#### App Provider Git Repository Structure

Each App Provider maintains a public or private Git repository with the following structure:

```
app-provider-repo/
├── README.md
├── apps/
│   ├── canton-coin/
│   │   ├── packages/
│   │   │   ├── splice-amulet-0.1.16_c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23/
│   │   │   │   ├── package.dar
│   │   │   │   ├── metadata.json
│   │   │   │   ├── metadata.json.sig
│   │   │   │   ├── audit-reports.json
│   │   │   │   └── build-config.json
│   │   │   └── splice-util-0.1.5_5a58024e2cc488ca9e0c952ec7ef41da3a1ed0a78ba23bacd819e5b30afb5546/
│   │   │       ├── package.dar
│   │   │       ├── metadata.json
│   │   │       ├── metadata.json.sig
│   │   │       ├── audit-reports.json
│   │   │       └── build-config.json
│   │   └── vetting-states/
│   │       ├── mainnet.json
│   │       ├── mainnet.json.sig
│   │       └── ...
│   └── global-sync-governance/
│       ├── packages/
│       │   └── splice-dso-governance-0.1.22_5c28530209b9ab37c5f187132cd826709bb18b0efe28411488ab750870414738/
│       │       ├── package.dar
│       │       ├── metadata.json
│       │       ├── metadata.json.sig
│       │       ├── audit-reports.json
│       │       └── build-config.json
│       └── vetting-states/
│           ├── mainnet.json
│           ├── mainnet.json.sig
│           └── ...
```

Signature files (`*.sig`) are described in [Signatures and Keys](#signatures-and-keys).

**Fixed and free parts of the layout**: tooling relies on `apps/<app>/packages/<package_name>-<package_version>_<package_id>/`, holding `package.dar`, `metadata.json` and the other package files, and on `apps/<app>/vetting-states/<network>.json`. The package ID in the directory name makes it unique. The repository name, the application names and `README.md` are chosen by the App Provider. Vetting states and application ownership are published only in this repository; [OCI distribution](#component-4-oci-distribution-optional) covers packages and their metadata.

#### Package Identifiers

All formats in this CIP identify a package with the same fields:

- **`package_name`** and **`package_version`**: the name and version recorded in the package itself.
- **`package_id`**: the package ID of the main package in the `.dar`, as 64 lowercase hex characters. This is the identifier a participant uses when it vets a package.
- **`dar_sha256`**: the SHA-256 of the `.dar` file, as 64 lowercase hex characters. A `.dar` contains the main package and its dependencies, and the same package ID can appear in `.dar` files that differ byte for byte, so the two values are not interchangeable.

`metadata.json`, `audit-reports.json` and attestations, which describe one published `.dar`, carry both `package_id` and `dar_sha256`. Files that only refer to packages, such as dependencies, vetting states and auditor index entries, carry `package_id`.

#### Source Tree Hash

Where a format refers to the source code of a package (`source_sha256`), the value is computed the same way everywhere so that it can be reproduced with standard tools:

1. Take `daml.yaml` and every file under the project's `source` directory, with paths relative to the project root and `/` as the separator.
2. For each file, write a line `<sha256 of the file contents in lowercase hex>  <path>` (two spaces, as printed by `sha256sum`).
3. Sort the lines by path in byte order and join them with `\n`, ending with a final `\n`.
4. `source_sha256` is the SHA-256 of that text, in lowercase hex.

#### Package Metadata Format

The `metadata.json` file for each package version follows this JSON schema. `dependencies` lists every package contained in the `.dar` other than the main package and the Daml standard library, including transitive dependencies. The examples in this document are shortened: splice-amulet 0.1.16 also depends on the Splice token standard API packages (`splice-api-token-*-v1`, `splice-api-featured-app-*`), which a complete file lists.

```json
{
  "schema_version": "1.0",
  "package_name": "splice-amulet",
  "package_version": "0.1.16",
  "package_id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
  "dar_sha256": "d799e1750bce6099daa996049a318e78f8b424e4e091268012fc3dc111b7a4cb",
  "release_date": "2026-02-27T00:00:00Z",
  "description": "Amulet token and rules of Canton Coin",
  "publisher": {
    "name": "Example App Provider",
    "email": "releases@app-provider.example.com",
    "organization": "Example App Provider Ltd",
    "domain": "app-provider.example.com",
    "key_id": "SHA256:93f//PEJ6/3yZ32EPfLafJZM3gzEAHI1Fge36DH8NKE",
    "repository_url": "https://github.com/app-provider/packages"
  },
  "dependencies": [
    {
      "package_name": "splice-util",
      "package_version": "0.1.5",
      "package_id": "5a58024e2cc488ca9e0c952ec7ef41da3a1ed0a78ba23bacd819e5b30afb5546"
    }
  ],
  "contact": {
    "security_email": "security@app-provider.example.com",
    "support_url": "https://app-provider.example.com/support"
  },
  "extensions": {}
}
```

#### Build Configuration Format

The optional `build-config.json` file points to an external build-verification system that can rebuild the package from source, and lists the inputs that system needs. This CIP does not define how the build is verified and does not run the verification itself.

```json
{
  "schema_version": "1.0",
  "verifier": {
    "name": "Example Build Verifier",
    "url": "https://build-verifier.example.com"
  },
  "inputs": {
    "source_repository": "https://github.com/app-provider/sources",
    "source_revision": "972ea9108ec365a84a00665eda13ffab473965b6",
    "source_sha256": "6a1b9102373f3999a0f10ff604d25b49a8c72a1b82abd94fd7b9b271b6fa5b4d",
    "daml_sdk_version": "3.3.0"
  },
  "extensions": {}
}
```

#### Package Audit Reports

The `audit-reports.json` file in each package directory lists the attestations published for this package:

```json
{
  "schema_version": "1.0",
  "package_name": "splice-amulet",
  "package_version": "0.1.16",
  "package_id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
  "dar_sha256": "d799e1750bce6099daa996049a318e78f8b424e4e091268012fc3dc111b7a4cb",
  "audit_results": [
    {
      "auditor_name": "Security Auditor Company",
      "attestation_id": "0fe57374-c79b-457a-a948-ee56cd332611",
      "audit_type": "delta",
      "audit_completion_date": "2026-02-26T00:00:00Z",
      "attestation_url": "https://raw.githubusercontent.com/auditor/audit-reports/main/reports/example-app-provider/splice-amulet-0.1.16_c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23/audit-report.json",
      "status": "passed"
    }
  ],
  "extensions": {}
}
```

#### Vetting States Format

The `vetting-states/` directory contains one JSON file per network (e.g., `mainnet.json`, `testnet.json`). Each file lists the complete set of packages the application needs on that network. It is a target set, not a list of changes: a new release replaces the file, and packages that are no longer listed are unvetted by the Validator Node Provider's tooling (see [Computing the Target Vetting State](#computing-the-target-vetting-state)).

```json
{
  "schema_version": "1.0",
  "app_name": "canton-coin",
  "network": "mainnet",
  "last_updated": "2026-03-01T10:00:00Z",
  "vet": [
    {
      "package_name": "splice-amulet",
      "package_version": "0.1.16",
      "package_id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
      "valid_from": "2026-03-10T00:00:00Z"
    },
    {
      "package_name": "splice-util",
      "package_version": "0.1.5",
      "package_id": "5a58024e2cc488ca9e0c952ec7ef41da3a1ed0a78ba23bacd819e5b30afb5546"
    }
  ]
}
```

Rules:

- `app_name` equals the name of the application's directory under `apps/`.
- `network` names the network or synchronizer the file applies to. The values `mainnet`, `testnet` and `devnet` refer to the Canton Network; other values may be used for private synchronizers.
- `vet` is closed under dependencies: every dependency of a listed package is also listed, including packages published by other applications or App Providers. Canton rejects vetting a package whose dependencies are not vetted. Packages of the Daml standard library (`daml-prim`, `daml-stdlib` and their parts) are not listed, here or in `dependencies` of `metadata.json`.
- `valid_from` is optional. It asks Validator Node Providers to vet the package only from the given time, so that a new version becomes active on all participants at the same moment. It maps to the lower vetting bound of the participant's package vetting API.
- `last_updated` increases with every new version of the file. Validator Node Providers do not apply a vetting state that is older than one they already applied.
- An application owns the packages stored in its own `packages/` directory. A vetting state only causes packages owned by the application to be unvetted; dependencies owned by other applications are never unvetted because of it.

#### App Provider README.md (Optional)

The `README.md` may include a **Security Audits** section. It can be generated from the `audit-reports.json` files:

```markdown
## Security Audits

This package has been validated by the following security auditors:

| Version | Package ID | Auditor | Type | Date | Attestation |
|---------|------------|---------|------|------|-------------|
| 0.1.16 | `c208d7ea…` | Security Auditor Company | delta | 2026-02-26 | [audit-report.json](https://github.com/auditor/audit-reports/blob/main/reports/example-app-provider/splice-amulet-0.1.16_c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23/audit-report.json) |
| 0.1.15 | `67fac2f8…` | Security Auditor Company | full | 2026-01-20 | [audit-report.json](https://github.com/auditor/audit-reports/blob/main/reports/example-app-provider/splice-amulet-0.1.15_67fac2f853bce8dbf0b9817bb5ba7c59f10e8120b7c808696f7010e5f0c8a791/audit-report.json) |

```

### Component 2: Audit Result Publication

An audit is published as a short signed attestation, `audit-report.json`. It carries what a Validator Node Provider needs to decide whether to deploy a package. The full audit report is a separate document in any format. It stays under the terms agreed between the App Provider and the Security Auditor and may be private. The attestation binds to it by hash, so a report that is disclosed later can be checked against the attestation.

#### Security Auditor Repository Structure

Each Security Auditor publishes its attestations in a public Git repository, either its own or a shared repository that indexes attestations from several auditors, such as the audit repository of a package registry. The layout of an auditor's own repository is:

```
security-auditor-reports/
├── README.md
├── reports/
│   ├── example-app-provider/
│   │   ├── splice-amulet-0.1.16_c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23/
│   │   │   ├── audit-report.json
│   │   │   ├── audit-report.json.sig
│   │   │   └── full-report.pdf        (optional, only if the report is public)
│   │   └── ...
│   └── ...
├── index.json
└── index.json.sig
```

#### Audit Report Format

```json
{
  "schema_version": "1.0",
  "attestation_id": "0fe57374-c79b-457a-a948-ee56cd332611",
  "auditor": {
    "name": "Security Auditor Company",
    "domain": "auditor.example.com",
    "repository_url": "https://github.com/auditor/audit-reports",
    "key_id": "SHA256:clSOgGyD7yWRATTGdbh1yOvTDnV5j4bt16TKxm/kkLA"
  },
  "package": {
    "package_name": "splice-amulet",
    "package_version": "0.1.16",
    "package_id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
    "dar_sha256": "d799e1750bce6099daa996049a318e78f8b424e4e091268012fc3dc111b7a4cb",
    "app_provider": "Example App Provider"
  },
  "audit_type": "delta",
  "previous_audit": {
    "attestation_id": "2a8488a8-6445-44db-b62e-df8e496d9df5",
    "package_id": "67fac2f853bce8dbf0b9817bb5ba7c59f10e8120b7c808696f7010e5f0c8a791"
  },
  "audit_completion_date": "2026-02-26T00:00:00Z",
  "reviewed_source": {
    "source_sha256": "6a1b9102373f3999a0f10ff604d25b49a8c72a1b82abd94fd7b9b271b6fa5b4d",
    "repository": "https://github.com/app-provider/sources",
    "revision": "972ea9108ec365a84a00665eda13ffab473965b6"
  },
  "daml_sdk_version": "3.3.0",
  "daml_lf_version": "2.1",
  "scope": ["Splice.Amulet", "Splice.AmuletRules"],
  "out_of_scope": ["Splice.Testing"],
  "trust_assumptions": ["The DSO party acts honestly"],
  "dependencies": [
    {
      "package_name": "splice-util",
      "package_version": "0.1.5",
      "package_id": "5a58024e2cc488ca9e0c952ec7ef41da3a1ed0a78ba23bacd819e5b30afb5546",
      "coverage": "usage_reviewed",
      "notes": "Calls into splice-util were reviewed; the package itself was not"
    }
  ],
  "severity_scale": {
    "id": "auditor-scale-v1",
    "levels": ["critical", "high", "medium", "low", "informational"],
    "methodology_url": "https://auditor.example.com/methodology"
  },
  "findings_summary": [
    { "severity": "high", "open": 0, "resolved": 2, "accepted_risk": 1 },
    { "severity": "medium", "open": 1, "resolved": 3, "accepted_risk": 0 }
  ],
  "open_critical_high": [],
  "accepted_risks": [
    { "finding_id": "F-03", "severity": "high", "description": "The DSO party can change fees without a delay" }
  ],
  "privileged_roles": [
    { "role": "DSO party", "capabilities": ["Can change fee configuration", "Can archive any Amulet rules contract"] }
  ],
  "upgrade_rights": {
    "upgradable_by": ["DSO party"],
    "description": "New versions are activated by a DSO governance vote"
  },
  "status": "passed",
  "full_report": {
    "sha256": "a9568fe1dc033085bdc52bcee1d5d1bc826dab02080b6d6175c6b52e545f7175",
    "disclosure_policy": "embargoed",
    "embargoed_until": "2026-06-01T00:00:00Z",
    "url": "https://auditor.example.com/reports/splice-amulet-0.1.16.pdf"
  },
  "extensions": {}
}
```

Field rules:

- **`package`** identifies exactly one `.dar` (see [Package Identifiers](#package-identifiers)). An attestation applies only to that package. Any code change produces a new package ID and needs a new attestation.
- **`audit_type`** is `full` or `delta`. A delta audit reviews the changes from a previously audited version and must reference it in `previous_audit`.
- **`reviewed_source`** is optional. When present, the auditor states that the source with this [source tree hash](#source-tree-hash) is what it reviewed and that it produces the package in `package`. `repository` and `revision` may be omitted when the source is private. This is the basis of the `auditor-attested` route (see [Verification Routes](#verification-routes)).
- **`scope`**, **`out_of_scope`** and **`trust_assumptions`** list what was reviewed, what was not, and what the auditor assumed.
- **`dependencies`** lists dependency packages with `coverage`: `in_scope` (reviewed as part of the audit), `usage_reviewed` (the way the package uses it was reviewed, the dependency itself was not) or `not_reviewed`. This does not endorse a dependency.
- **`severity_scale`** is required. Every severity value in the attestation uses a level from this scale, and `methodology_url` explains it. The schema cannot check this; validation tooling does.
- **`findings_summary`** is required and is the required record of open Critical and High findings. It gives, for each severity level, the number of findings that are open, resolved, or accepted as a risk.
- **`open_critical_high`** optionally lists open findings at the two highest levels (`finding_id`, `severity`, `description`). An auditor may omit it to avoid disclosing a vulnerability before it is fixed; the counts in `findings_summary` are always present.
- **`accepted_risks`** lists findings the App Provider accepted without a fix.
- **`privileged_roles`** and **`upgrade_rights`** describe which parties have powers beyond those of ordinary users, and who can publish an upgrade of the package.
- **`status`** is optional: `passed`, `conditionally_passed` or `failed`. Auditors that do not issue a verdict leave it out.
- **`full_report`** binds the attestation to the full report by its SHA-256. `disclosure_policy` is `public`, `private` or `embargoed` (with `embargoed_until`). `url` is required for `public` and may be given for the other policies once the report is available.
- The attestation is signed by the auditor in a detached `audit-report.json.sig` file (see [Signatures and Keys](#signatures-and-keys)).

An attestation does not expire. It stops applying when the code changes, because the new package has a different package ID. An auditor that later finds a serious problem in a package it attested revokes the attestation through its index file.

#### Security Auditor Index File

Each auditor maintains a signed `index.json` that lists its attestations and the ones it has revoked:

```json
{
  "schema_version": "1.0",
  "auditor": {
    "name": "Security Auditor Company",
    "organization": "Security Auditor Company Ltd",
    "website": "https://auditor.example.com",
    "repository_url": "https://github.com/auditor/audit-reports",
    "contact_email": "audits@auditor.example.com"
  },
  "recent_audits": [
    {
      "attestation_id": "0fe57374-c79b-457a-a948-ee56cd332611",
      "package_name": "splice-amulet",
      "package_version": "0.1.16",
      "package_id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
      "app_provider": "Example App Provider",
      "audit_completion_date": "2026-02-26T00:00:00Z",
      "attestation_url": "https://raw.githubusercontent.com/auditor/audit-reports/main/reports/example-app-provider/splice-amulet-0.1.16_c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23/audit-report.json"
    }
  ],
  "revoked": [
    {
      "attestation_id": "50fc3899-535e-4842-9ea8-a7b26287aab1",
      "package_id": "0ceebe7f6a5426fef6535151ed8a203f91e8e947ea39286cb6a8473babf6c66a",
      "revoked_on": "2026-04-01T00:00:00Z",
      "reason": "A critical finding was found after the attestation was published"
    }
  ],
  "extensions": {}
}
```

### Component 3: Validator Node Provider Validation Process

Before deploying a third-party package, a Validator Node Provider:

1. Locates the package in the App Provider's repository, checks that `metadata.json` is valid against its schema and signed by the App Provider (see [Signatures and Keys](#signatures-and-keys)), that the SHA-256 of the downloaded `.dar` equals `dar_sha256`, that the main package in the `.dar` has the declared `package_id`, and that the declared `dependencies` are exactly the packages contained in the `.dar` other than the main package and the Daml standard library.
2. Collects the attestations listed in `audit-reports.json` and fetches them from the auditors' repositories.
3. Checks each attestation: its signature verifies against a trusted key of the auditor, the `package_id` and `dar_sha256` match the package being deployed, the attestation is not listed as revoked in the auditor's signed `index.json`, and, when the full report is available, its SHA-256 matches `full_report.sha256`.
4. When it follows the App Provider's vetting state, checks that the vetting state is signed by the App Provider and that its `last_updated` is not older than the vetting state it applied before for the same application and network.
5. Decides, according to its own policy, which audits it trusts and which findings it accepts. The policy may require several audits, a specific auditor, or the provider's own review.

How a Validator Node Provider records its decisions is up to the provider and is not part of this standard.

#### Computing the Target Vetting State

A Validator Node Provider computes the vetting state of its participant from all applications it integrates in a single pass, because applications share dependencies:

1. **Vet set**: the union of the `vet` lists of all integrated applications for the network, after the provider's policy has accepted every package in them. If the policy rejects a package, the application it belongs to is not integrated in this pass, rather than integrated without that package.
2. **Unvet set**: packages that are vetted on the participant, are owned by one of the integrated applications (by package name), and are not in the vet set. A package that is already vetted but no longer passes the policy, for example because its attestation was revoked, is reported, and the tooling proposes to unvet it as a separate change.
3. **Apply**: upload the `.dar` files of packages in the vet set that are missing on the participant with `vetAllPackages = false`, then send one request to the participant's package vetting API (`/v2/package-vetting/update` in the JSON Ledger API, or its gRPC equivalent) that first unvets the unvet set and then vets the vet set, passing `valid_from` where given. Changes in one request are applied in order. Packages of the Daml standard library contained in the uploaded `.dar` files are vetted in the same request if they are not vetted yet; they are never unvetted. The tooling should run the request with `dry_run` first. The request is sent only after the operator approves the computed changes; unvetting is approved separately, because it can break workflows that use the package.

The common case is to unvet by package name and then vet the versions that should be active, for example unvet all packages named `splice-amulet` and vet `splice-amulet` 0.1.16. This is allowed when the integrated applications own all packages with that name and the name is already present on the participant. A reference that matches no package causes the participant to reject the whole request, so for a name that is not yet on the participant, or packages shared with other applications, the unvet set is referenced by package ID as found on the participant.

The following layout is one way to organize this and is informative, not part of the standard:

```
validator-provider-repo/
├── apps/                     # App Provider repositories, as git submodules
│   ├── splice/
│   └── example-app-provider/
├── auditors/                 # Security Auditor repositories, as git submodules
│   └── example-auditor/
├── policy.yaml               # which apps, auditors, keys and verification routes are accepted
└── vetting/
    └── mainnet.json          # computed vetting request, reviewed as a diff in each pull request
```

Updating a submodule shows the new packages, attestations and vetting states as a diff. The reasons for a change live in the commit or pull request. The provider can list itself as an auditor where it does its own review. The format of the policy file and of the computed request is left to tooling.

#### Verification Routes

An audit covers source code, while a participant runs the compiled package. A validation tool reports how the link between the two was established for a package, using one or more of these routes:

- **`source-reproducible`**: an external build-verification system, named in `build-config.json`, rebuilt the package from the source with the given source tree hash and obtained the same `package_id`. Examples are source-to-DAR recompilation with `damlc` and hermetic builds. This standard records where the evidence comes from; it does not define or run the verification.
- **`auditor-attested`**: a valid, unrevoked attestation contains `reviewed_source`, so the auditor signed that the reviewed source produces this `package_id` and `dar_sha256`. This route also covers packages whose source is not public.
- **`lf-reconstructed`**: the Validator Node Provider inspected code reconstructed from the compiled Daml-LF of the package itself. This route does not depend on any source supplied by the publisher.

A package for which no route applies is reported as `unverified`. Which routes are acceptable is part of the Validator Node Provider's policy.

### Component 4: OCI Distribution (Optional)

App Providers may also publish their packages as OCI (Open Container Initiative) artifacts, instead of or in addition to Git. Standard OCI registries can then store them and make them discoverable.

#### OCI Artifact Mapping

Packages should be published to a registry at `oci://<registry>/<app-provider>/<package-name>:<version>`. Consumers should reference a published artifact by digest (`oci://<registry>/<app-provider>/<package-name>:<version>@sha256:<digest>`), so that the reference pins the exact content. The OCI artifact should contain the same file structure as the Git repository under the versioned package directory:

```
/
├── package.dar
├── metadata.json
├── metadata.json.sig
├── audit-reports.json
└── build-config.json
```

#### OCI Annotations

So that tools can find a package without downloading the whole artifact, these fields of `metadata.json` should be mapped to OCI annotations:

```json
{
  "org.opencontainers.image.title": "splice-amulet",
  "org.opencontainers.image.version": "0.1.16",
  "org.opencontainers.image.vendor": "Example App Provider",
  "org.canton.daml.package-id": "c208d7ead1e4e9b610fc2054d0bf00716144ad444011bce0b02dcd6cd0cb8a23",
  "org.canton.daml.dar-sha256": "d799e1750bce6099daa996049a318e78f8b424e4e091268012fc3dc111b7a4cb"
}
```

### Signatures and Keys

#### Signed Files

The files that a Validator Node Provider relies on are signed by the party responsible for them. The other files only point to signed files and are not signed.

| File | Signed by | Signature |
|---|---|---|
| `metadata.json` | App Provider | required |
| `vetting-states/<network>.json` | App Provider | required |
| `audit-report.json` (attestation) | Security Auditor | required |
| `index.json` of an auditor (lists revoked attestations) | Security Auditor | required |
| `audit-reports.json`, `build-config.json`, `README.md` | — | not signed |

`metadata.json` contains `package_id` and `dar_sha256`, so the App Provider's signature also covers the `.dar` it describes. The vetting state is signed because it tells operators which packages to vet and unvet: a forged vetting state could unvet the current version of an app or vet an older vulnerable one, even though each package in it is genuine. The auditor's `index.json` is signed because it carries revocations.

#### Signature Format

A signature is a detached file next to the signed file, named `<file>.sig` (for example `metadata.json.sig`). It signs the exact bytes of the file, so JSON canonicalization is not needed.

Signatures use the SSH signature format with the namespace `canton-package-metadata`:

```
ssh-keygen -Y sign -f <private-key> -n canton-package-metadata metadata.json
ssh-keygen -Y verify -f allowed_signers -I <key_id> -n canton-package-metadata -s metadata.json.sig < metadata.json
```

In `allowed_signers`, each trusted key is listed with its `key_id` as the principal, for example `SHA256:clSOgGyD7yWRATTGdbh1yOvTDnV5j4bt16TKxm/kkLA ssh-ed25519 AAAAC3Nza…`.

Supported key types are `ssh-ed25519` and `ecdsa-sha2-nistp256`, including their hardware-backed `sk-` variants. A key is identified by its `key_id`, which is the SHA-256 fingerprint of the public key as printed by `ssh-keygen -lf` (for example `SHA256:clSOgGyD7yWRATTGdbh1yOvTDnV5j4bt16TKxm/kkLA`). `metadata.json` names the key used to sign it in `publisher.key_id`, and an attestation in `auditor.key_id`, so a verifier knows which key to look up.

#### Key Publication

An App Provider or a Security Auditor publishes its public keys in a key file:

```json
{
  "schema_version": "1.0",
  "owner": {
    "name": "Security Auditor Company",
    "role": "auditor",
    "domain": "auditor.example.com"
  },
  "keys": [
    {
      "key_id": "SHA256:clSOgGyD7yWRATTGdbh1yOvTDnV5j4bt16TKxm/kkLA",
      "public_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIIHsILTiiW7dPOmZBJ2vwMVfoyUzZZzY2Kraa5Zm1dmQ",
      "valid_from": "2026-01-01T00:00:00Z",
      "valid_until": "2027-01-01T00:00:00Z"
    },
    {
      "key_id": "SHA256:65JnXRyao++cM+1i0s3rCRINqsCIo7qFNpzNy8HwZzw",
      "public_key": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIE8UXSkwTg039IA0kMWg6tNyDeScj6ox6iQvc9Vt07cq",
      "valid_from": "2025-01-01T00:00:00Z",
      "revoked": { "revoked_on": "2025-12-01T00:00:00Z", "reason": "Key compromised" }
    }
  ],
  "extensions": {}
}
```

The key file is published in one or both of these places:

- **The owner's domain**, at `https://<domain>/.well-known/canton-package-keys.json`. The key is bound to whoever controls the domain.
- **A shared key registry** that reviews and records publisher and auditor identities, such as the keys repository of a package registry. The registry uses the same key file format.

A key that is retired by setting `valid_until` must not be used for new signatures. Signatures already made with it remain valid; an SSH signature carries no signing time, so this is not checked by verifiers. A compromised key is marked `revoked`; every signature made with it is rejected, and the owner re-issues the affected files with a new `key_id` and signs them with a key that is not retired or revoked.

#### Verification

Signatures are checked by the Validator Node Provider's own tooling, on its machine or in its CI, before anything is uploaded to or vetted on a participant. The provider's policy lists which key sources and which owners it trusts, for example "the auditor whose keys are published on `auditor.example.com`" or "this publisher in the shared registry". A signature is accepted when:

1. its key is found in a key file from a trusted source and is not revoked (a retired key is accepted, see [Key Publication](#key-publication));
2. the owner of that key file has the role that signs this kind of file: `publisher` for `metadata.json` and vetting states, `auditor` for attestations and `index.json`;
3. that owner is trusted by the provider's policy.

The signer is the owner of the key file. Names and domains inside the signed file are for people and do not establish who signed it; tooling may warn when they differ from the key file owner. A vetting state must be signed by the same owner as the `metadata.json` files of the application's packages, and an `index.json` by the same owner as the attestations it lists.

Signatures protect against changes to files in a compromised repository, but not against a repository that withholds newer files, for example by hiding a revocation or serving an older vetting state. The `last_updated` check in the validation process rejects a vetting state older than one already applied, but cannot detect a newer one that is withheld. Validator Node Providers that need protection against this should take keys and revocations from a shared registry with a rollback-protected repository policy and compare what they fetch with what they fetched before.

### JSON Schemas

The JSON schemas for the formats in this CIP are:

- **Package Metadata**: `schemas/metadata.schema.json`
- **Build Configuration**: `schemas/build-config.schema.json`
- **Package Audit Reports**: `schemas/audit-reports.schema.json`
- **Application Vetting State**: `schemas/vetting-state.schema.json`
- **Security Audit Report**: `schemas/audit-report.schema.json`
- **Security Auditor Index**: `schemas/auditor-index.schema.json`
- **Key File**: `schemas/keys.schema.json`

The schemas use JSON Schema draft-07. The `examples/valid/<schema>/` directory holds files that each schema must accept, and `examples/invalid/<schema>/` holds files that it must reject; each invalid file breaks one rule, named in its file name. `tests/validate.py` checks both sets and the JSON examples in this document:

```
pip install -r tests/requirements.txt
python3 tests/validate.py
```

## Motivation

In recent conversations between Digital Asset and wallet providers (both retail and enterprise) who host their own validator nodes, the following feedback was consistently communicated:

**Security Risks and Malicious Code**

Node operators are highly concerned about uploading malicious DAR files. There are two primary concerns here:

1. Risk to their validator and environment: They fear potential exploits and the risk that a DAR could break their validator.

2. Risk to their App Users: unknowingly signing malicious transactions.

Node operators also want to ensure that source code which has been vetted equates exactly to the DAR files uploaded to their nodes.

**Version Control, Composability & Operational Overhead**

There is anxiety surrounding the continual maintenance and testing required for initial DARs and subsequent new versions. Providers specifically called out "version hell", the sparse matrix of version compatibility for composability, and how dependencies are handled and enforced.
Providers are concerned about the operational effort required to load DARs onto validators. They'd like this as automated as possible.

Version compatibility problems shrink as applications stop depending on each other's templates directly and compose through interfaces instead. The dependencies that remain are handled by requiring each vetting state to include all dependencies of its packages, so that a Validator Node Provider can compute one consistent vetting state for all applications it hosts.

## Rationale

### Design Decisions

#### Why Git-based Publishing

Anyone can inspect the history of changes, developers and organizations already know the tools, and free hosting such as GitHub keeps costs low. Each publisher runs its own repository, so there is no central host that everyone depends on.

Git is the transport. The integrity of the published data comes from signatures on the files themselves, so it does not depend on the security of the hosting service.

#### Why Detached SSH Signatures

A detached signature over the exact bytes of a file avoids JSON canonicalization, which is a common source of signatures that fail to verify. The SSH signature format can be created and checked with `ssh-keygen`, which is available on all common platforms, supports hardware-backed keys, and is already used for signing Git commits.

#### Why JSON for Metadata

JSON is easy for people to read and for tools to parse, and every ecosystem supports it. JSON Schema lets tooling validate each file. The namespaced `extensions` object and schema versioning let the formats grow.

#### Why No Required Registry

The standard works with plain Git repositories run by each App Provider and Security Auditor, so no party has to wait for a registry operator to publish. Shared registries, such as the package registry and keys repository of the Obsidian package distribution proposal (#533), can carry the same signed files and add rollback protection. No registry is required, and none is a source of trust by itself: which repositories, registries and keys a Validator Node Provider accepts is part of its policy.

#### Why Standardized vs. Custom Formats

With one format, validator node software can parse any auditor's reports and compare audits from different auditors without custom integration. Auditors spend their time on security analysis instead of designing a format.

#### Why Attestations Do Not Expire

An audit covers a specific state of the code, and a calendar date does not change that code. Every code change produces a new package ID, so an attestation never applies to code it did not cover. Upgrades are covered by a new attestation, usually a delta audit against the previously audited version. When an auditor learns of a serious problem after publishing, it revokes the attestation in its index file, and Validator Node Providers check for revocation before deploying.

#### Why a Signed Attestation Instead of the Full Report

App Providers often require audit reports to stay confidential or to be redacted, and publishing open findings before they are fixed can expose users. The attestation carries what a Validator Node Provider needs to decide, and binds to the full report by hash so the report can be verified whenever it is disclosed.

### Alternatives Considered

#### Centralized Smart Contract Registry

A smart contract on Canton could store all audit results. We rejected this because it adds on-ledger traffic costs, needs its own governance, makes every participant trust the registry operator, and puts audit records on the ledger, which raises privacy concerns.

#### OAuth/Authentication for APIs

We do not require authentication on audit result URLs because:
- Attestations, auditor index files and key files are meant to be public; a full report may stay private, and access to it is outside this standard
- Package IDs are already visible in the vetting state of the topology
- Authentication adds operational complexity for auditors
- Validator node software would need credential management
- Auditors run separate repositories, with no shared login system

#### Single Standardized Audit Template

The attestation fixes the fields a Validator Node Provider needs, but not how findings are written. Auditors differ in expertise and methodology, and findings should follow the risks of each package. A rigid template would push audits toward filling in boxes.

## Backwards Compatibility

This is a new standard, so it does not affect anything that exists today. Each party can adopt it at its own pace:

- App Providers can begin publishing metadata without affecting existing processes
- Security Auditors can start using the standard format for new audits
- Validator Node Providers can adopt verification procedures at their own pace

Existing packages without audits remain usable; Validator Node Providers just have no audit data to base the decision on.

## Reference Implementation

This directory contains the parts of the reference implementation that define the formats:

- `schemas/`: JSON Schemas for every file format in this CIP.
- `examples/valid/` and `examples/invalid/`: files that each schema must accept or reject.
- `tests/validate.py`: checks the schemas against both sets of examples and against the examples in this document.

Signing and verifying files needs no custom tool: signatures are made and checked with `ssh-keygen -Y` (see [Signature Format](#signature-format)), and hashes with `sha256sum`.

Open-source tooling for Validator Node Providers is being built under the Canton Development Fund proposal [Canton Application Metadata and Deployment Standardization](https://github.com/canton-foundation/canton-dev-fund/pull/606). It validates a package against this CIP (schemas, signatures, hashes, attestations, revocations and the [verification route](#verification-routes)), checks its dependencies against a participant, computes the [target vetting state](#computing-the-target-vetting-state) as a plan of uploads and vetting changes, and applies the plan only after the operator approves it. Links to it will be added here when it is published. Build-verification evidence for the `source-reproducible` route and a shared registry for the same files are provided by the Obsidian package distribution proposal ([#533](https://github.com/canton-foundation/canton-dev-fund/pull/533)).

## Changelog

* **2026-03-05:** Initial Draft
* **2026-12-09:** Revision after review: small required core with extensions, package ID and DAR hash, signed audit attestations with revocation, verification routes, detached signatures and key publication, target vetting states, JSON Schemas with valid and invalid examples and tests
