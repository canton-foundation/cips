<pre>
  CIP: TBD
  Layer: Applications
  Title: Canton Network Party Profiles
  Author:
    Uladzislaŭ Kokosh (PixelPlex)
    Simon Meier (Digital Asset)
  License: CC0-1.0
  Status: Draft
  Type: Standards Track
  Created: 2026-01-27
  Requires: Canton Network Credentials Standard (https://github.com/canton-foundation/cips/pull/204)
</pre>

## Abstract

Define a standard set of party profile properties for credentials on the Canton Network,
and rules for how apps display profile information published by parties themselves and by other issuers.
The profiles build on the [Canton Network Credentials Standard](https://github.com/canton-foundation/cips/pull/204)
and are informational, not verified identity information.

## Specification

A party profile consists of the claims with the properties defined in this CIP that are part of credentials held by the party.
The claims are published using the [Canton Network Credentials Standard](https://github.com/canton-foundation/cips/pull/204), either:

- **self-published** by the party itself (issuer = holder), or
- **issuer-published** by another party (issuer ≠ holder), e.g., an app provider publishing metadata about a party it interacts with.

Every claim with a property defined by this CIP describes the holder of the credential.
Such claims MUST leave `subject` unset, and apps MUST ignore a claim with a property defined by this CIP if its `subject` is set.

Note that the Canton Credential Registry requires the authorization of both the issuer and the holder,
so an issuer-published profile in that registry is always one that the holder agreed to and can revoke.
It also expires records at the end of a free period (90 days by default) unless a longer lease was paid for,
so publishers keep a profile by renewing it before it expires, which by default burns no CC.
The issuer and the holder renew a record jointly, so an issuer-published profile lapses if either of them stops renewing it.
To change a profile, publishers SHOULD replace its previous records by passing them in `oldCredentials` of the update that publishes the new ones,
as a property left out of a new record otherwise remains visible from an older one.

Profile claims are informational.
They neither establish legal identity nor prove ownership of an external account or resource.
Apps SHOULD NOT treat profile claims as verified identity attributes, or map user input such as a recipient name to a party by matching it against profile claims,
unless they have additional information about the issuer of the credential.
`preferred-name` is an exception only for display: apps display it after verifying it as specified below.

### Party Profile Properties

This CIP defines the following properties in its `cip-<nr>` namespace, where `<nr>` is the number assigned to this CIP.
Publishers, i.e., self-publishers and other issuers, SHOULD encode the values as specified for each property.
Credentials covered by the Canton Network Credentials Standard are public,
so publishers SHOULD publish only values that are meant to be public, in particular for `email`, `phone`, and `mail`.
Registries are not required to validate claim values, so apps MAY ignore values that do not conform to this specification.

For every claim value they render, including values of properties not defined by this CIP, apps:

- MUST escape the value when rendering it;
- SHOULD render the value isolated from the surrounding text, e.g., using Unicode bidirectional isolation, so that it cannot reorder adjacent text such as the party ID;
- MUST check that the value conforms to its property's encoding before using it as a URI or a link, e.g., to load an avatar image,
  or to render a website, `mailto:`, `tel:`, or social profile link,
  and MUST NOT present a non-conforming value as a link.
  Values of properties not defined by this CIP MUST NOT be presented as links unless a standard that the app implements defines their encoding.

For `social:*` properties, apps MUST treat a value as conforming for building a link only if the whole value matches `[A-Za-z0-9_][A-Za-z0-9._-]*`,
preceded by `in/` or `company/` for `social:linkedin`.

#### `cip-<nr>/display-name`

Human-readable name used for UI display.

- Publishers SHOULD encode the value as a Unicode string of at most **64 Unicode code points**.
- Apps MAY gracefully truncate the rendered value.

#### `cip-<nr>/preferred-name`

Fully Qualified Party Name (FQPN) under which the party prefers to be displayed,
as defined by the [Canton Party Name Resolution Standard](https://github.com/canton-foundation/cips/pull/171).

- Publishers SHOULD encode a valid FQPN.
- Apps MUST use only the value from the self-published section,
  and MUST NOT display it unless it resolves back to the party, as specified by that standard.
- Apps MUST ignore a value whose `<network>` is not the network they display the party on.

#### `cip-<nr>/description`

Short description of the party for UI display.

- Publishers SHOULD encode the value as a Unicode string of at most **280 Unicode code points**.
- Apps MAY gracefully truncate the rendered value.

#### `cip-<nr>/keywords`

Keywords describing the party.

- Publishers SHOULD encode a comma-separated list of Unicode keywords, most significant first, e.g., `defi,wallet` or `defi, wallet`.
- Apps MAY split the value on commas, trim surrounding whitespace from each keyword, and display only a subset, e.g., the first few keywords.

#### `cip-<nr>/notice`

Short notice about the party, e.g., a status or deprecation warning.

- Publishers SHOULD encode the value as a Unicode string of at most **280 Unicode code points**.
- Apps MAY highlight the value as a notice, but SHOULD NOT do so for a notice from an unknown issuer, and MAY gracefully truncate it.

#### `cip-<nr>/avatar`

Avatar reference for UI rendering as a user profile image.

- Publishers SHOULD encode an `https://` URL or an `ipfs://` URI conforming to RFC 3986.
- Apps MAY ignore values that are invalid or unsupported URIs.
- Apps SHOULD load `avatar` images directly only for known-issuer sections and for the self-published section of their own user, and otherwise only through a proxy.
- Apps that load avatars on a server SHOULD NOT load URLs that resolve to internal addresses.
- Apps MUST render avatars only as images, e.g., an SVG in an `<img>` element rather than inline, so that they cannot run scripts.

#### `cip-<nr>/website`

Website associated with the party.

- Publishers SHOULD encode an absolute `https://` URL without userinfo, conforming to RFC 3986.
- Apps MAY display a non-conforming value as plain text.

#### `cip-<nr>/email`

Contact email address.

- Publishers SHOULD encode a value conforming to the RFC 5322 `addr-spec` syntax.
- Apps MAY render a conforming value as a `mailto:` link built as specified by RFC 6068.

#### `cip-<nr>/phone`

Contact phone number.

- Publishers SHOULD encode an E.164 string, e.g., `+15551234567`.
- Apps MAY render a conforming value as a `tel:` link.

#### `cip-<nr>/location`

Generic location, e.g., `New York, USA`.

- Publishers SHOULD encode the value as a Unicode string of at most **128 Unicode code points**.

#### `cip-<nr>/mail`

Physical mailing address.

- Publishers SHOULD encode the value as a Unicode string of at most **256 Unicode code points**.

#### `cip-<nr>/social:telegram`

Telegram username.

- Publishers SHOULD encode a value conforming to the Telegram username format, without a leading `@`.
- Apps MAY render the value with a leading `@`, and MAY link to `https://t.me/<value>`.

#### `cip-<nr>/social:x`

X (formerly Twitter) username.

- Publishers SHOULD encode a value conforming to the X username format, without a leading `@`.
- Apps MAY render the value with a leading `@`, and MAY link to `https://x.com/<value>`.

#### `cip-<nr>/social:github`

GitHub user or organization name.

- Publishers SHOULD encode a value conforming to the GitHub user or organization name format.
- Apps MAY link to `https://github.com/<value>`.

#### `cip-<nr>/social:linkedin`

LinkedIn user or company profile.

- Publishers SHOULD encode the value as `in/<name>` for a user or `company/<name>` for a company,
  where `<name>` conforms to the LinkedIn vanity name format.
- Apps MAY link to `https://www.linkedin.com/<value>`.

#### `cip-<nr>/social:discord`

Discord username or user ID.

- Publishers SHOULD encode a value conforming to the Discord username or user ID format.

### Party Profile Resolution

Apps retrieve the profile claims of a party `p` from the following sources:

- **Ledger API**: wallets SHOULD read the profile of their own user from the credentials held by that user, as listed by the user's validator node via the Ledger API.
  This covers all issuers and all registries.
- **Credential Lookup API**: for any party, apps MAY query `(property, issuer, p, p)` with `effectiveOnly = true`
  for each property defined by this CIP that they display and each issuer whose section they show:
  `p` itself for the self-published section, and each known issuer, see "Party Profile Display".
  The first returned record is that registry's selected one for that property and issuer.
- **Network explorers**: the Credential Lookup API can only filter by holder if the issuer is specified, so it cannot efficiently find unknown issuers.
  Apps MAY use network explorers that offer lookups by holder, see "Rich Credential Lookup" in the Canton Network Credentials Standard, to find the sections of unknown issuers.

Apps MUST ignore claims of credentials whose validity period is not effective, as defined by the Canton Network Credentials Standard.
Apps SHOULD ignore `expiresAt`, which only states when the registry may archive the record.

Apps SHOULD query the Canton Credential Registry by default,
and MAY query additional registries according to an explicit application-specific policy.
The same policy applies to records listed via the Ledger API: apps MUST ignore records whose `admin` is not a registry that their policy admits, as other registries may not require the holder's authorization.
Apps MUST also check that the `admin` of such a record is a signatory of its contract, as listed in its create event.
Apps SHOULD read the Canton Credential Registry using BFT reads, e.g., through the Scan proxy of their validator node, see "BFT Reads" in the Canton Network Credentials Standard.
When using records from multiple registries, including those listed via the Ledger API, apps MUST apply a deterministic registry priority order.

#### Claim Deduplication

For each issuer, each property MUST have at most one selected value.
A value from a higher-priority registry takes precedence.
Within one registry, apps MUST apply the last-write-wins semantics for duplicates defined by the Canton Network Credentials Standard, see "Handling Duplicates".
For records listed via the Ledger API, apps apply this rule per registry, i.e., per `admin`.
They order the records by the `created_at` of their create events, which is their ledger effective time, with contract id ascending as the tie-break.
They do not order them by `createdAt`, which in the Canton Credential Registry is taken from a request time that can be up to 24 hours old.

Claims from different issuers are not deduplicated against each other,
so the same property can appear once in each issuer's section.

### Party Profile Display

Apps MUST NOT merge claims from different issuers.
Instead, they display them per issuer as follows.

A **full profile view**, e.g., a profile page, MUST present the profile as an ordered list of **issuer sections**.
Each section contains the selected claims of one issuer about the party.
The sections MUST be ordered as follows:

1. The **self-published** section, if present.
2. One section per other **known issuer**, i.e., an issuer that the displaying app has explicitly allowlisted,
   in the app's allowlist order.
3. One section per remaining **unknown issuer** that the app found, if any, in a deterministic order, which SHOULD be by issuer party ID.

An issuer MUST appear in at most one section, and empty sections MUST be omitted.

Within each section, apps MUST render the properties defined by this CIP before other claims.
They MAY render, after them and ordered by property, other claims whose `subject` is unset, e.g., properties of later versions of this CIP or of the issuer's own namespace,
which they can find via the Ledger API or network explorers.

A **compact view**, e.g., a list row, a chip, or a send dialog, MAY show profile claims.
If it does, it MUST take all of them from a single section: the first of the self-published and known-issuer sections, in the order above, that contains a property the view is designed to show.
Compact views MUST NOT use the section of an unknown issuer.
Compact views MUST NOT show claims from the self-published section unless they also show the party ID, not only its hint, or a name that resolves to the party, e.g., its preferred name.

In a full profile view, apps SHOULD label each section with a compact view of its issuer, SHOULD mark unknown-issuer sections as unknown, and MAY hide unknown-issuer sections by default.

## Motivation

Party IDs are the identity anchors on the Canton Network,
but they are hard for humans to tell apart and remember.
There is no standardized way to attach human-readable metadata to a party, such as a display name, an avatar, or contact details,
either by the party itself or by the app providers that interact with it.

This CIP defines such metadata on top of the Canton Network Credentials Standard,
so that apps, e.g., wallets and explorers, can display parties consistently,
and app providers can start publishing metadata about the parties they interact with at their own pace.

## Rationale

### Issuer Sections Instead of a Merged Profile

Profiles are displayed as one section per issuer rather than as a single merged profile.
This keeps the provenance of every claim visible, so that a claim made by an unknown issuer cannot pass for one made by the party itself or by a known issuer.
It also lets app providers publish metadata under the properties defined by this CIP independently of each other,
and lets apps adopt such issuers one by one via their allowlist.

Which issuers to trust differs between apps.
This CIP therefore leaves it to apps to decide which issuers they treat as known, which additional registries they query and how they prioritize them,
and whether they show the sections of unknown issuers by default.

### Display Rules Against Impersonation

Compact views show a party in little space, e.g., in a send dialog, where mistaking one party for another costs money.
Any party can self-publish any display name or avatar, and it chooses the hint of its party ID freely,
so compact views show self-published claims only next to what the party cannot copy: its party ID or a name that resolves back to it.
Claims of known issuers are trusted by the app's choice, and claims of unknown issuers are not shown in compact views.
Sections are labelled with their issuer as a compact view for the same reason.

Loading an avatar URL reveals the viewer's IP address to whoever chose the URL,
so apps load directly only URLs chosen by known issuers or by their own user.

The view of the `Credential` interface is computed by the template that implements it,
so a record listed via the Ledger API can state any `admin`.
Only the signatories of its contract show which registry created it.

### Namespaced Properties

All properties use the `cip-<nr>` namespace of this CIP,
so that profile data observed on the network can be traced back to its specification.
New properties can be added by amendments to this CIP, or by a separate CIP where appropriate.
Apps do not need to recognize new properties, so such additions do not break them.

### Relation to ENS

The properties are based on the [ENSIP-5](https://docs.ens.domains/ensip/5#global-keys) text records of ENS.
This CIP does not reuse the ENS key strings as-is.
The differences are:

- All properties use this CIP's `cip-<nr>` namespace, see [Namespaced Properties](#namespaced-properties).
- Properties use kebab-case, like the properties defined in the Canton Network Credentials Standard,
  e.g., `display-name` rather than `display`.
  ENS `display` also has name-matching rules that do not apply to Canton party IDs.
- A website is `website` rather than `url`.
- Social handles are grouped as `social:*` rather than as reverse-DNS service keys such as `com.github`,
  and X is `social:x` rather than `com.twitter`.
- `social:linkedin` contains `in/<name>` or `company/<name>` rather than only a name, so that users and companies can be told apart.
- Avatars do not support `data:` or `eip155:` URIs, see [No Inline Avatar Images](#no-inline-avatar-images).

The covered ENSIP-5 global keys, under this CIP's names, are
`display-name` (`display`), `avatar`, `description`, `keywords`, `notice`, `email`, `phone`, `location`, `mail`, and `website` (`url`).
The covered service keys are `social:github` (`com.github`), `social:x` (`com.twitter`), `social:telegram` (`org.telegram`), and `social:linkedin` (`com.linkedin`).
This CIP additionally defines `preferred-name` and `social:discord`, which have no ENSIP-5 counterpart.

The following ENSIP-5 service keys are not defined here:

- the legacy `vnd.*` aliases (`vnd.github`, `vnd.twitter`, `vnd.peepeth`), which ENSIP-5 replaced by `com.*` keys;
- `com.peepeth`, as it refers to a defunct service;
- `io.keybase`, which can be added by an amendment if there is a concrete need.

### Relation to Party Name Resolution

The [Canton Party Name Resolution Standard](https://github.com/canton-foundation/cips/pull/171) (CPRP) standardizes human-readable party names:
their format, their resolution to party IDs and back, and how apps render them.
The `preferred-name` property, which CPRP uses to choose the name to display for a party, is defined in this CIP,
as it is another kind of self-published party metadata.
Unlike the other properties, a preferred name is verified before use: apps display it only if it resolves back to the party.
The display name in CPRP is the canonical form of a resolved name, not the `display-name` property of this CIP.

### One Value per Property and Issuer

Each issuer's section shows at most one value per property,
following the last-write-wins semantics of the Canton Network Credentials Standard.
An app therefore never has to choose between, e.g., two display names from the same issuer.

Multiple values for the same property are still visible if they come from different issuers, as each issuer has its own section.
A second value from the same issuer, e.g., a second email address, can be supported later by an additional property defined by this CIP,
rather than by making every property multi-valued.

### No Inline Avatar Images

ENS avatars, as specified by [ENSIP-12](https://docs.ens.domains/ensip/12), also accept `data:` URIs with inline images and `eip155:` references to NFTs.
This CIP does not.
Claim values are stored on-ledger, and the Canton Credential Registry limits them to at most 4096 characters,
which is too small for most images.
Resolving an NFT reference would require apps to query an Ethereum chain.
An `https://` URL or an `ipfs://` URI keeps the image bytes off-ledger.

## Examples

### Example 1: Console Wallet

The Console Wallet app is represented by the party `<console-wallet-party>`.
Its self-published credential, for which issuer = holder = `<console-wallet-party>`, contains the following claims:

| Property | Value |
|---|---|
| `cip-<nr>/display-name` | `Console Wallet` |
| `cip-<nr>/preferred-name` | `mainnet:dns:consolewallet.io` |
| `cip-<nr>/description` | `Self-custodial wallet on the Canton Network` |
| `cip-<nr>/website` | `https://consolewallet.io` |
| `cip-<nr>/social:telegram` | `ConsoleWallet` |
| `cip-<nr>/social:x` | `ConsoleWallet` |

### Example 2: Console Wallet User

Alice, a Console Wallet user with the party `<alice-party>`, self-publishes the following claims:

| Property | Value |
|---|---|
| `cip-<nr>/display-name` | `Alice` |
| `cip-<nr>/preferred-name` | `mainnet:cns:alice.unverified.cns` |
| `cip-<nr>/avatar` | `ipfs://<cid>` |

Console Wallet also publishes a credential about her, for which issuer = `<console-wallet-party>` and holder = `<alice-party>`,
with a contact email address that she agreed to make public:

| Property | Value |
|---|---|
| `cip-<nr>/email` | `alice@example.com` |

The CC View explorer treats Console Wallet as a known issuer.
Its profile page for Alice therefore shows two sections: first Alice's self-published claims, then the claims of Console Wallet.
A send dialog, which is a compact view, shows only Alice's self-published claims,
e.g., her display name and avatar next to her preferred name, or next to `<alice-party>` if the preferred name does not resolve back to her.

### Example 3: Impersonation Attempt

A party `<mallory-party>` self-publishes the claims `cip-<nr>/display-name` = `Console Wallet`
and `cip-<nr>/preferred-name` = `mainnet:dns:consolewallet.io`.
The preferred name resolves to `<console-wallet-party>` rather than to `<mallory-party>`, so apps do not display it.
The display name is unverified, so it does not make `<mallory-party>` Console Wallet:
compact views, e.g., a send dialog, show it only together with `<mallory-party>`.

### Example 4: Non-Conforming Website

A credential contains the claim `cip-<nr>/website` = `not-a-url`.
The value does not conform to the encoding of `website`, so apps may display it as plain text but not as a link.

## Backwards Compatibility

This CIP is backwards compatible: it only defines properties and how apps interpret them.

## Reference Implementation

This CIP requires no changes to the Canton Network Credentials Standard or to its registries.
The display of party profiles is expected to be implemented in CC View and Console Wallet.

## Changelog

- 2026-12-XX: Reworked after review and aligned with the Canton Network Credentials Standard as of 2026-12-04: profile sections per issuer, other claims after the properties of this CIP, `preferred-name` taken over from CPRP, properties aligned with ENSIP-5, rules for compact views.
- 2026-01-27: Initial draft

## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)
