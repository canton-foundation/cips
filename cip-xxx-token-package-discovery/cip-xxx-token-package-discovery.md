<pre>
  CIP: TBD
  Layer: Applications
  Title: Token Package Discovery
  Author: PixelPlex Inc. (Nikita Gerasimenok, Uladzislaŭ Dzemidovich, Eugene Birski)
  Status: Draft
  Type: Standards Track
  Created: 2026-10-09
  License: CC0-1.0
  Requires: 0056, 0112, Canton Network Credentials (https://github.com/canton-foundation/cips/pull/204)
</pre>

## Abstract

This CIP defines claim properties that list the Daml packages of a token in the Canton Credential Registry. The instrument admin publishes them in a self-published credential, together with a URL template that gives a DAR for each listed package. The admin can also point to the credential of a package provider, such as the provider of its registry, whose packages clients then add to the admin's own list. Clients look the claims up by instrument, check each download against its package id, and leave each vetting decision to the node operator. This CIP adds no new Daml interface and no new API.

## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## Specification

This CIP uses credential, claim, subject, Credential Lookup API, and Canton Credential Registry as defined in the [Canton Network Credentials CIP](https://github.com/canton-foundation/cips/pull/204). It is final only once that CIP is published in a Splice release. The first Splice release that contains the Canton Credential Registry is the minimum version for publishers and clients.

An instrument is a token on CIP-0056, CIP-0112, or both. It is identified by its admin party `instrumentAdmin` and its instrument id text `instrumentId`, which CIP-0056 and CIP-0112 hold in `InstrumentId.id`. Token packages are the packages a node needs to use the instrument's active contracts, including older versions that those contracts still use. Packages of a Daml SDK or Splice release are not token packages.

A package provider is a party that publishes token packages used by the instruments of other admins, for example the provider of a shared registry. A client is any wallet, exchange, custody backend, explorer, or application backend that integrates the instrument.

### Claims

The admin publishes the claims using a self-published credential (issuer = holder = `instrumentAdmin`) in the Canton Credential Registry. A package provider publishes its packages the same way, as issuer and holder of its own credential. The Canton Credential Registry creates a credential only with the authorization of its issuer and its holder, so only that party can publish these claims. A client MUST ignore claims whose issuer or holder is not the party it queries, which is `instrumentAdmin` or the package provider that the admin names. `cip-xxxx` stands for the number this CIP receives.

| Property | Value | Required |
| --- | --- | --- |
| `cip-xxxx/token-packages` | Number of parts `n` as a decimal integer, `0` or more | MUST |
| `cip-xxxx/token-packages/<i>` | Part `i` of the package list: comma-separated package ids, for `i` from `0` to `n - 1` | MUST, one per part |
| `cip-xxxx/dar-url-template` | `https` URL that contains `{packageId}` once | MUST when `n` is above `0` |
| `cip-xxxx/token-packages-from` | Party id of a package provider | MAY |
| `cip-xxxx/token-packages-from-subject` | Subject of the provider's credential, in encoded form | MAY, only with `cip-xxxx/token-packages-from` |
| `cip-xxxx/upgrade-notes-url` | `https` URL of notes for integrators about the changes this credential introduces | MAY |

A package id is the 64-character lowercase hexadecimal Canton package id. Parts follow the comma-separated form of `cip-tbd/credential-registry-urls` in the Credentials CIP, without spaces. `<i>` is written in decimal without leading zeros. Each part holds at least one package id, and no package id appears twice in the list. The order of package ids carries no meaning. `n` MAY be `0` only in a credential that has `cip-xxxx/token-packages-from`.

Replacing `{packageId}` in the template with a listed package id gives the URL of a DAR that contains that package, as its main package or as a dependency. The same DAR MAY be served under the URLs of all the packages it contains. A DAR URL MUST be served to every caller without an access token and MAY redirect.

The Credentials CIP limits a claim value to 4096 characters and a credential to 32 claims. A part therefore holds at most 63 package ids. The count, the template, the reference to a provider, and the upgrade notes take up to five claims, so one credential has room for at least 27 parts, or 1701 token packages. The list holds only the packages that active contracts use and the packages that the credential introduces. The publisher SHOULD remove a package once no active contract uses it.

### Package provider

An admin MAY use `cip-xxxx/token-packages-from` to name a package provider. Clients then add the packages of the provider's effective credential to the admin's own list. The provider's credential is the one with issuer and holder equal to that party and the subject given in `cip-xxxx/token-packages-from-subject`, or with the subject unset if that claim is absent. It carries the same claims as the admin's, with its own template and upgrade notes. Clients ignore `cip-xxxx/token-packages-from` in a provider's credential, so a reference is never followed further.

Referring to a provider is optional. An admin that wants to control every package of its instruments lists them in its own credential.

### Subject

The claim subject is `instrumentId`. Each UTF-8 byte outside the subject character set of the Credentials CIP, and every `%`, is written as `%` followed by two uppercase hexadecimal digits. The encoded subject MUST be at most 255 characters. An `instrumentId` equal to the admin party id is published with the subject unset.

An admin whose instruments all need the same token packages MAY publish the claims once with the subject unset. At any point in time, an effective credential with subject `instrumentId` takes precedence over an effective credential with the subject unset. A client never combines claims from both.

A package provider chooses its subjects freely, for example one per package set, so that an instrument refers only to the set it uses.

### Publication rules

These rules apply to admins and package providers alike.

1. The publisher publishes all claims of one subject in one credential per validity period. A credential carries claims of one subject only.
2. Each time, the publisher replaces all credentials of a subject in one `CredentialFactory_UpdateCredentials` call, which lists every active credential of the subject in `oldCredentials`. Validity periods do not overlap. Renewal before `expiresAt` follows the same rule or uses the expiration extension of the Credentials CIP.
3. To announce a change, the publisher publishes the current credential with `validUntil` set to the time of the change. It publishes the next credential with `validFrom` set to the same time. It SHOULD do so as soon as the time of the change is known, and at least 14 days before the change. To cancel an announced change, the publisher replaces the credentials again without the next credential.
4. A replacement for a token package with the same package name MUST be an upgrade that is compatible under Daml smart contract upgrades. Any other change SHOULD be described at the `cip-xxxx/upgrade-notes-url` of the next credential.
5. To withdraw a package, the publisher publishes a new list without it. Archiving all credentials of a subject ends publication.

A registry operator that hosts the admin party publishes with that party's authorization, as for any self-published credential.

### Client behavior

A client that integrates an instrument:

1. Obtains `instrumentAdmin` and `instrumentId` from its counterparty, the instrument's CIP-0056 metadata API, or an explorer.
2. Queries the Credential Lookup API for property `cip-xxxx/token-packages`, with issuer and holder `instrumentAdmin`, the encoded `instrumentId` as subject, and `effectiveOnly = true`. It uses the BFT read described in the Credentials CIP.
3. If that query returns no effective record, it repeats the query with subject `instrumentAdmin` and `effectiveOnly = true`. In the Credentials CIP, a subject equal to the holder matches claims with the subject unset. The effective record that step 2 or, failing that, this query returns is the admin's record. A record that is not yet effective never hides an effective one.
4. Takes the first returned record on the Global Synchronizer and ignores all other records. From it, the client reads the claims of this CIP that have the same subject as the `cip-xxxx/token-packages` claim. The record carries all claims of the credential. The record fails the checks if a part from `0` to `n - 1` is missing, a part beyond them is present, or a value does not have the form above.
5. If the admin's record has `cip-xxxx/token-packages-from`, queries the provider's record in the same way: property `cip-xxxx/token-packages`, issuer and holder the provider, and the subject from `cip-xxxx/token-packages-from-subject` or, without it, the provider's party id. It applies step 4 to that record. The package set of the instrument is the admin's list together with the provider's list.
6. For each listed package not yet found in a verified DAR, downloads the DAR at the URL from the template of the record that lists it, decodes it, and recomputes every package id from the archive bytes. The DAR MUST contain the package whose id was used in the URL. A package found in a downloaded DAR is not downloaded again. Only listed packages and their dependencies are candidates for vetting.
7. Checks every unlisted dependency. It SHOULD reject the instrument unless each one is in `daml/dars.lock` of a Splice release, test packages excluded, or defines no templates and no interfaces.
8. Vets nothing on its own. It reports the result of its checks, and the node operator approves each vetting change, case by case or through an allowlist of admin parties. A client MUST NOT vet packages only because a holding of the instrument arrived.
9. Queries the admin's and, if referred to, the provider's subjects with `effectiveOnly = false` at least daily and applies last-write-wins as in the Credentials CIP. A record whose `validFrom` is later than the record time that the lookup reports in `synchronizerTimes` is an announced change, kept apart from the current package set. From its `validFrom`, it applies under the rule of step 3. The client completes steps 4 to 8 for the announced record before that time. If the announced record of the admin names a different provider or provider subject, step 5 reads the record of that provider, and the client queries its subject daily from then on.

A package that leaves the list is not an instruction to unvet it. Missing claims mean the instrument publishes nothing under this CIP, not that it needs no packages. A client keeps its last verified state when claims disappear, expire without renewal, or fail the checks of steps 4, 6, and 7, and when the BFT read fails. This holds for the provider's record as for the admin's. It reports each of these conditions to the node operator. It discards an announced change that is no longer returned. A client that first reads a change less than 14 days before its `validFrom`, or after it, applies steps 4 to 8 to it without delay.

### Non-goals

- Public data about holdings, holders, and activity is out of scope.
- Package hosting, version resolution, and audit attestations are left to package registries, such as [Dev Fund #533](https://github.com/canton-foundation/canton-dev-fund/pull/533).

## Motivation

A node can use a CIP-0056 or CIP-0112 token only after it has vetted the token's packages. Today issuers send DARs to each integrator by direct message and announce upgrades the same way. Every integration and every upgrade repeats this manual work.

Many instruments run on the same registry packages. Without a shared list, every issuer would republish each release of its registry provider, on whatever notice it gets.

The Credentials CIP uses self-published credentials for discovery, including the CIP-0056 registry URLs. Token packages follow the same pattern.

## Rationale

The DAR URLs are a stopgap. If DARs become available on-ledger, the `cip-xxxx/dar-url-template` claim is dropped and the package list stays.

One template replaces a URL per DAR, so the number of DARs does not count against the 32 claims, and the list can be split over numbered parts. The count in `cip-xxxx/token-packages` keeps the lookup on one property and lets a client detect a missing part. Parts are numbered from `0`, as indexes are elsewhere in Daml and the Ledger API.

A package provider publishes its packages once, under its own validity periods and announcements, and every instrument that refers to it follows. By referring to a provider, the admin lets that provider choose part of its package set. This is why the reference is optional. A reference names a subject, so that an instrument uses only the package set it needs, and it is not followed further, so that the set of parties a client trusts for an instrument stays at two.

An earlier draft used a separate `TokenDisclosure` contract and a registration check. The credential needs neither, and the client ends up trusting less than it may seem.

The client trusts the instrument admin. It already does so under CIP-0056, since the admin party issues the token in the first place. The registry adds no new party to trust: it creates the credential only with the admin's authorization, so nobody else can publish a package list for the token. A package provider is trusted only when the admin names it.

The client trusts the Super Validators as a group, not one by one. It accepts a record only when more than a third of the Super Validator nodes return it, so a single faulty or dishonest node can neither forge a credential nor hide one.

The client does not trust the DAR hosts. It downloads each DAR, recomputes its package ids and drops any file that does not contain the package it was fetched for. A broken or hostile host can delay an update, but it cannot slip in different code.

What the standard does not protect against is a compromised admin or provider key. Whoever holds it can publish any package list, as they could already issue the token itself. In that case the operator's approval before vetting is the last check.

Values are plain text because the DAR carries package name and version. The package id is the hash that the client recomputes.

## Examples

The provider `registry-provider::1220ffff` publishes the packages of its registry with subject `registry-v1`:

| Property | Value |
| --- | --- |
| `cip-xxxx/token-packages` | `1` |
| `cip-xxxx/token-packages/0` | `4444…,5555…` |
| `cip-xxxx/dar-url-template` | `https://registry-provider.example/dars/{packageId}.dar` |

The admin `example-issuer::1220abcd` runs the token `EXUSD` on that registry. Its own packages are `2222…` and its dependency `1111…`, both in one DAR. On 2026-12-15 at 12:00 UTC a new package `3333…` upgrades `2222…`. Active contracts still use `2222…`, so it stays listed.

The admin publishes a credential with subject `EXUSD`:

| Property | Value |
| --- | --- |
| `cip-xxxx/token-packages` | `1` |
| `cip-xxxx/token-packages/0` | `1111…,2222…` |
| `cip-xxxx/dar-url-template` | `https://example-issuer.example/dars/{packageId}.dar` |
| `cip-xxxx/token-packages-from` | `registry-provider::1220ffff` |
| `cip-xxxx/token-packages-from-subject` | `registry-v1` |
| `cip-xxxx/upgrade-notes-url` | `https://example-issuer.example/exusd/upgrades` |

The admin's host serves the same DAR at the URLs for `1111…` and `2222…`. A client downloads it once, finds both packages in it, and downloads the provider's DARs for `4444…` and `5555…`.

To announce the change, the admin publishes this credential with `validUntil` 2026-12-15T12:00:00Z and a second one in one call. The second has the same subject and claims, `validFrom` 2026-12-15T12:00:00Z, the part `1111…,2222…,3333…`, and its own upgrade notes.

A wallet operator approves `1111…`, `2222…`, `4444…` and `5555…` now and `3333…` before the change.

## Backwards compatibility

This CIP is additive and opt-in per instrument. It changes no CIP-0056 or CIP-0112 interface, route, or registry.

## Reference implementation

TBD: a publisher tool, a client library with test vectors, and a conformance checker, proposed in [Dev Fund #1116](https://github.com/canton-foundation/canton-dev-fund/pull/1116).
