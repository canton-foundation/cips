<pre>
  CIP: TBD
  Layer: Applications
  Title: Token Registry Public Reads
  Author: PixelPlex Inc. (Nikita Gerasimenok, Uladzislaŭ Dzemidovich, Eugene Birski)
  Status: Draft
  Type: Standards Track
  Created: 2026-11-23
  License: CC0-1.0
  Requires: 0056, 0112
</pre>

## Abstract

This CIP defines three public, unauthenticated reads on the CIP-0056 registry of an instrument, so that explorers and wallets can show any party's holdings in the same format for every registry. The reads return the position of one party, the net change of that party's balance in each update, and the transfers into and out of that party's accounts. The instrument admin turns each read on per instrument through the `supportedApis` map that CIP-0056 already serves. Positions and balance changes work for instruments on CIP-0056 and on CIP-0112. Transfers need the event log of CIP-0112.

## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## Specification

This CIP uses instrument, registry URL, and `supportedApis` as CIP-0056 defines them, and account and event log as CIP-0112 defines them. The instrument admin is `InstrumentId.admin`, which equals `adminId` in the registry info. A server is one deployment at one registry URL; a decentralised instrument admin has one per node.

A holding is an active contract that meets all of these:

1. it implements `HoldingV1`, `HoldingV2`, or both;
2. its view has `instrumentId` equal to `{admin: <instrument admin>, id: <instrumentId of the path>}`;
3. its signatories, as its create event reports them, include the instrument admin.

The view of a contract is its `HoldingV2` view, or its `HoldingV1` view if it implements only `HoldingV1`.

The OpenAPI definition [`public-reads-v1.yaml`](open-api/public-reads-v1.yaml) is normative for paths, parameters, field types, and status codes. This text is normative for everything else. If the two conflict, this text wins.

### Listing

A read is a public endpoint of this API. Each read has its own key in the `supportedApis` map of `GET {registryUrl}/registry/metadata/v1/instruments/{instrumentId}`. Listing the key enables the read for that instrument, and removing it disables the read. The value of the key is the minor version of the OpenAPI definition, `0` for this version. The `v1` in keys and paths is the major version of this API and is independent of the token standard version. `XXXX` stands for the number of this CIP.

| Key | Read | Token standards |
| --- | --- | --- |
| `cip-XXXX-public-reads-positions-v1` | [Holder position](#holder-position) | CIP-0056, CIP-0112 |
| `cip-XXXX-public-reads-balance-changes-v1` | [Balance changes](#balance-changes) | CIP-0056, CIP-0112 |
| `cip-XXXX-public-reads-events-v1` | [Events](#events) | CIP-0112 |

1. A registry MUST list a key for each instrument for which it serves that read, and only for those.
2. A registry MUST NOT list the events key for an instrument unless, for every regular account that the instrument admin does not own, the instrument admin reports through the event log every holdings change and every incoming and outgoing transfer. CIP-0112 requires this of the event log for all regular accounts, and by listing the key the registry asserts that it holds for this instrument.
3. A registry MUST NOT list the balance-changes or the events key for an instrument without the positions key.

For a decentralised instrument admin such as the DSO party of Canton Coin, listing a key follows that party's governance.

### Common rules

- Servers MUST serve the reads without authentication, and SHOULD allow cross-origin requests from any origin.
- Each response carries `asOf`, a record time on the Global Synchronizer, and reflects every update up to it. Servers SHOULD advance `asOf` with the offset checkpoints of the Ledger API, and `asOf` SHOULD NOT decrease between responses of one registry URL. A client treats a response with an older `asOf` than one it already has as stale.
- Values are encoded as the JSON Ledger API encodes them. Times are RFC 3339 in UTC with up to microsecond precision, and clients keep the microseconds. Amounts are `Decimal` strings. Servers sum them as `Decimal` values, and clients compare them as numbers.
- A well-formed party id with no data gets 200 with zero sums and empty lists.
- Lists are paged as in the CIP-0056 metadata API, and servers SHOULD cap `pageSize`.
- Servers ignore unknown parameters, and clients ignore unknown fields. A client that sends a parameter added in minor version n first checks that the value of the key is at least n.

Errors use the CIP-0056 error body, a JSON object with a string field `error`:

| Status | `error` | When |
| --- | --- | --- |
| 400 | `bad-request` | A parameter is missing or invalid, or two parameters exclude each other. |
| 400 | `invalid-page-token` | The server does not accept the `pageToken`. The client restarts without it. |
| 404 | `unknown-instrument` | The registry does not serve the `instrumentId`. |
| 404 | `not-enabled` | The instrument's `supportedApis` omits the read key. |
| 429 | `rate-limited` | The server limits the call rate. |
| 500 | `view-failed` | A view that the read depends on failed. Holder position and balance changes only. |
| 500 | any other text | The server failed to answer. |
| 503 | any text | The server has not finished its initial ingestion. |

Servers SHOULD send `Retry-After` with 429 and 503. Clients retry 429, 503, and 500 other than `view-failed`.

### Views and accounts of holdings

A server MUST derive the reads only from what its own participant serves to the instrument admin party: the updates in the `TRANSACTION_SHAPE_LEDGER_EFFECTS` shape and the active contracts, with their `HoldingV1` and `HoldingV2` interface views. To get them, the server subscribes for that party with cumulative filters that combine a wildcard filter with interface filters for `HoldingV1` and `HoldingV2`, with `includeInterfaceView` set, since a wildcard filter alone returns no interface views. The server considers only contracts assigned to the Global Synchronizer and updates on it.

A server uses for each holding the view that it ingested with the holding: the `viewValue` of the interface view in the create or assign event, or in the active contract set from which the server started. It keeps that view while the holding is active and does not compute it again. An interface view whose `viewStatus` is not OK is a failed view.

The account of a holding that implements `HoldingV2` is `account` in its `HoldingV2` view. For a holding that implements only `HoldingV1`, it is the account that the standard upcast of `splice-token-standard-utils` derives from the `HoldingV1` view:

- `owner` is the view `owner`, or none when that is the stub party `specialAccountOwnerStubV1`, `cip-112_no-owner::1220000000000000000000000000000000000000000000000000000000000000abcd`;
- `provider` is the value of the metadata key `cip-112/account.provider` parsed as a party id, or none if the key is absent or its value is not a party id;
- `id` is the value of the metadata key `cip-112/account.id`, or `""`.

An account without an owner is a special account, such as `cip-112/mint` or `cip-112/burn`. Holdings in special accounts are not part of any read. Other accounts are regular. Two accounts are equal when their `owner`, `provider`, and `id` are equal, where an absent field equals `null`.

### Account selection

A party's accounts are the regular accounts whose `owner` is the party. All reads take the same optional parameters to select among them. Provider and account id are filtered independently, and omitting both parameters for one side selects all accounts on that side.

- `provider=<party>` selects accounts with that provider, and `noProvider=true` those without one.
- `accountId=<text>` selects accounts with that non-empty id, and `defaultAccount=true` those with the id `""`.

`provider` with `noProvider=true`, `accountId` with `defaultAccount=true`, and an empty `accountId` are each a `bad-request`.

### Holder position

`GET {registryUrl}/registry/public-reads/v1/instruments/{instrumentId}/holder?party={partyId}`

The response gives the position of one party in one instrument:

- `total`, `unlocked`, and `locked`: sums of the view `amount` over the holdings in the selected accounts. They are returned only on the first page, which is requested without `pageToken`. A holding counts as locked while its view carries a `lock`, expired or not. `total` equals `unlocked` plus `locked`.
- `holdings`: one entry per holding, with its contract id, the interface id of the view in package-name form, `createdAt`, and the view. The server MUST NOT drop or add view fields. Entries are ordered by contract id ascending, compared by Unicode code point.
- `changedAt`: the record time of the latest update at or before `asOf` that created, archived, assigned, or unassigned a holding in the selected accounts. If the server cannot know that update for an active holding, for example because the participant pruned older history, `changedAt` is the later of the latest such update that the server knows and the record time from which the server has ingested. It is null only when the selected accounts hold nothing and the server knows no such update.

The optional parameter `lock` filters only `holdings`: `all` (default), `unlocked`, or `locked`. The sums always cover the selected accounts in full.

`createdAt` is the ledger effective time of the creating transaction, and the `expiresAfter` of a lock is relative to it. `changedAt` and `asOf` are record times, and clients do not order `createdAt` against them.

The read MUST fail with 500 and `view-failed` if the view failed for a contract that is active, implements `HoldingV1` or `HoldingV2`, is signed by the instrument admin, and has the queried party as a stakeholder. Because a failed view carries no instrument id, such a contract fails the party's position in every instrument of that instrument admin.

The `pageToken` is the contract id of the last holding of the previous page, and the server returns the holdings whose contract id is greater. The token is valid at every server of the registry. Each page carries its own `asOf` and `changedAt`. A client that needs a consistent snapshot checks that `changedAt` is equal across pages.

### Balance changes

`GET {registryUrl}/registry/public-reads/v1/instruments/{instrumentId}/balance-changes?party={partyId}`

The response lists the net change of the balance of each selected account of the party in each update. It needs no event log.

For one update and one account, `delta` is the sum of the view `amount` of the holdings in that account that the update created or assigned to the Global Synchronizer, minus the sum for those that it archived or unassigned from it. A holding that the update both created and archived adds nothing. Each pair of an update and a selected account with a non-zero `delta` is one balance change, with these fields:

- `updateId` and `recordTime`: the update id and the record time of the transaction or reassignment;
- `account`: the account, with `owner` the queried party and `provider` always present, `null` when none;
- `delta`: the net change, negative when the balance went down.

`updateId` and `account` together identify a balance change. `delta` includes fees that the party paid by archiving its holdings. The balance changes of an account between `historyStart` and `asOf` add up to the change of its `total` over that time. A balance change carries no reason or counterparty, and several transfers in one update give one balance change per account.

The read fails with 500 and `view-failed` when an update with a record time between `historyStart` and `asOf` created, assigned, archived, or unassigned a contract whose failed view would fail the party's position. The server SHOULD move `historyStart` past such an update in responses for that party.

Balance changes are ordered by `recordTime` descending, then by `updateId` and by the `provider` and `id` of `account` ascending, compared by Unicode code point with `null` first.

### Events

`GET {registryUrl}/registry/public-reads/v1/instruments/{instrumentId}/events?party={partyId}`

The response lists the transfers that moved an amount into or out of the selected accounts of the party, as the instrument admin reported them in the event log: exercises of the choice `EventLog_HoldingsChange` of the interface `#splice-api-token-transfer-events-v2:Splice.Api.Token.TransferEventsV2:EventLog`. The server recognizes the choice by `choice` and by the package name, module, and entity of the interface that `interfaceId` names, whatever the package version. `interfaceId` carries a package id, which the server resolves to its package name.

In each update, the server takes the exercises of that choice whose argument `admin` is the instrument admin and that are not nested under another exercise of the choice. An exercise E is nested under an exercise F when `F.nodeId < E.nodeId ≤ F.lastDescendantNodeId`, as the JSON Ledger API reports these fields in the `TRANSACTION_SHAPE_LEDGER_EFFECTS` shape. `logIndex` is the 0-based position of an exercise among the unnested exercises of its update, ordered by `nodeId`. Only the order of node ids is used, since they can differ between participants.

Of the unnested exercises, the server uses those whose `account.owner` is the queried party and whose `account` is selected. Each entry of their `transferLegSides` whose `instrumentId` equals the instrument and whose `otherside` differs from `account` is one event of kind `transfer`:

- `kind`: `transfer`. Later minor versions MAY add kinds, each with its own fields and identity. Clients skip kinds they do not know.
- `updateId`, `recordTime`: of the update.
- `logIndex`, and `sideIndex`, the 0-based position of the entry in `transferLegSides`.
- `legId`: the reported `transferLegId`, opaque to clients.
- `direction`: `sent` for `SenderSide`, `received` for `ReceiverSide`.
- `counterparty`: `otherside.owner`, when the other side is a regular account. Otherwise `otherAccountId`: `otherside.id`. Exactly one of the two is present.
- `account`: the account, with `owner` the queried party and `provider` always present, `null` when none.
- `amount`.

`updateId`, `logIndex`, and `sideIndex` together identify a `transfer` event. A leg between two accounts of the same owner is an event on each account, with `counterparty` set to the owner. The sender's and the receiver's events of a leg have the same `updateId` and `legId`. A client may pair them by `updateId` and `legId` only when that pair is unique in the update, since implementations reuse fixed leg ids like `""`, `leg0`, `mint`, and `burn`.

A call with `party` equal to the instrument admin is a `bad-request`: the registry need not report the accounts that the instrument admin owns.

Events need not add up to the change of the position. An implementation can charge fees that it reports only in metadata, as Canton Coin does.

Events are ordered by `recordTime` descending, then by `updateId` ascending, compared by Unicode code point, and by `logIndex` and `sideIndex` ascending.

### History

These rules apply to balance changes and events alike.

The `pageToken` is an opaque cursor after the last entry of the previous page. It is valid only at the server that issued it, which can encode internal offsets in it. The order of entries is the same on every server. A client that syncs new entries re-reads from the first page until it reaches an entry it already has, or the last page.

Each response carries `historyStart`. Every entry whose `recordTime` is at or after `historyStart` and at or before `asOf` is part of the answer. `historyStart` MUST NOT be earlier than any of these:

1. the record time from which the server has ingested every create, archive, and reassignment of the instrument's holdings and knows the view of every holding active at that time;
2. for events, the record time from which the instrument admin meets listing rule 2;
3. the `asOf` at which the server first saw the key of the read listed, unless the instrument admin configured the server to publish earlier entries. The server stores that time. When the key is removed and listed again, the new listing counts.

`historyStart` can move forward, for example after pruning.

### Privacy

One call returns the balances, balance changes, or transfers of the party that the caller names. By following `counterparty`, a caller can rebuild most of the holder set and the transfer graph of an instrument from one known party, for example an exchange. The other reads still link parties: balance changes of two parties with the same `updateId`, and usually two positions with the same `changedAt`, come from the same transaction.

Holding views are published unchanged, including `meta`, the account `provider` and `id`, the lock holders, and the lock `context`. They reveal custody relationships and the counterparties of pending operations. An instrument admin that lists a key SHOULD keep personal data out of `meta` and lock `context`.

Listing a key does not replace an agreement with the holders. An instrument admin that lists a key MUST state the publication in the instrument's terms, and SHOULD state there when a view `amount` is not the spendable amount, for example because of holding fees. Removing a key stops further publication, and data already read stays with the readers.

### Security considerations

The reads are unauthenticated, so a server SHOULD rate-limit them. Servers MUST serve the reads only over HTTPS. Responses are not signed, and clients rely on the registry for correctness and completeness.

For a decentralised instrument admin, each server answers alone from its own participant. Clients find the servers through the registry URLs in the CNS entry of the instrument admin, as CIP-0056 describes. Servers can differ in `asOf`, `historyStart`, `changedAt`, and the values in holding views when they vetted different package versions.

Shared caches MAY cache responses, and servers SHOULD send `Cache-Control`.

### Non-goals

- A directory of the holders of an instrument, or instrument-wide lists of balance changes or events.
- Total supply, which the CIP-0056 metadata API already reports.
- History of locks, merges, splits, and transfer instructions or allocations that moved no amount.
- The metadata and reason of a transfer, which can carry personal data.
- Reads in ascending order or from a cursor that a client keeps across servers. A later minor version can add them.
- Reads by an account provider over the accounts it provides.

### API evolution

- Editorial changes need no new version.
- Backwards-compatible changes, like new optional parameters, response fields, or event kinds, raise the minor version. They need an amendment to this CIP when they change normative behaviour, and a new event kind always does.
- A new holding interface or `direction` value needs a new major version.
- Changes that alter or remove behaviour need an amendment and new keys and paths with the next major version, for example, `cip-XXXX-public-reads-positions-v2`.

## Motivation

Under CIP-0056 a holding is visible only to its stakeholders, so there is no standard way for anyone else to read a party's position or its history. Explorers and wallets on validators that do not host the party build this separately for each registry today, or cannot build it at all. Scan already serves similar data for Canton Coin in its own format, and stays unchanged.

The reads suit instruments whose holders accept that their balances are public, like Canton Coin and utility tokens meant for open use. Instruments of regulated issuers whose terms promise confidentiality are not expected to turn the reads on.

## Rationale

The registry serves reads at the registry URL because its participant hosts the instrument admin, which signs every holding and sees every event log exercise of the instrument. The keys go into `supportedApis` of the instrument, since CIP-0056 uses the registry info only for registry-wide APIs.

Separate keys let an instrument admin publish balances without their history, or without the transfer graph.

Balance changes give CIP-0056 instruments a history without interpreting their transactions. They are computed only from creates, archives, and reassignments of holdings signed by the instrument admin, and servers that ingested the same views compute the same balance changes. The reads derive no transfers for CIP-0056 instruments, because CIP-0056 defines no algorithm for it and servers would disagree. CIP-0112 has the instrument admin report the legs in the event log.

Expired locks count as locked because the lock stays in the view until a choice changes the holding. Whether such a holding can be spent depends on the implementation and on ledger time, which the server does not check.

Nested event log exercises are skipped so that an event log implementation cannot add events inside a report of the instrument admin. Event identity is based on positions within the update, because a one-step transfer has no instruction contract id.

There is no quorum rule for decentralised instrument admins. CIP-0056 has none for its off-ledger APIs either, and the reads are meant for display and analysis. A client that needs more assurance can compare servers.

Today only the participants of a holding's stakeholders can read it. Instruments that list a key give up this protection. The reads use party ids instead of pseudonyms so that an integrator can match a holding to a party it knows.

Account selection uses explicit parameters like `noProvider=true` instead of empty values like `provider=`, because HTTP clients, code generators, and proxies often drop empty query values. Calls for an instrument without the key return 404, because a 403 would look like a permission problem.

## Examples

The registry of `example-issuer::1220eeee…` serves `EXUSD`, an instrument on CIP-0112, with all three keys, and `LEGACY`, an instrument on CIP-0056 only, with the positions and balance-changes keys. Party ids are shortened here; the OpenAPI definition has full responses.

The registry mints 19 EXUSD to Alice, `alice::1220aaaa…`. Alice locks 4 of them, which splits her holding into 15 unlocked and 4 locked. She then sends Bob, `bob::1220bbbb…`, 5 EXUSD in one update, which archives Alice's unlocked holding of 15.0 and creates one of 10.0 for her and one of 5.0 for Bob.

- Alice's position has `total` "14.0", `unlocked` "10.0", `locked` "4.0", and `changedAt` the record time of the transfer.
- Alice's balance changes are `delta` "-5.0" for the transfer and "19.0" for the mint; the lock adds none. Bob's include `delta` "5.0" with the same `updateId` as Alice's "-5.0".
- If the registry reports Alice's account in the first event log exercise of the transfer and Bob's in the second, Alice's events include one with `logIndex` 0, `sideIndex` 0, `direction` `sent`, and `counterparty` Bob, and Bob's one with the same `updateId` and `legId`, `logIndex` 1, `direction` `received`, and `counterparty` Alice.
- The events read for `LEGACY` returns 404 `not-enabled`, and any read for an instrument the registry does not serve returns 404 `unknown-instrument`.

## Backwards compatibility

This CIP is additive and opt-in per instrument and per read. It adds no Daml interface and changes no existing contract or route. A registry without the keys is unaffected.

## Reference implementation

The draft OpenAPI definition is [`public-reads-v1.yaml`](open-api/public-reads-v1.yaml). A server implementation is TBD.

## References

- [CIP-0056](https://github.com/canton-foundation/cips/blob/main/cip-0056/cip-0056.md): Canton Network Token Standard, including the token metadata API and registry URL discovery.
- [CIP-0112](https://github.com/canton-foundation/cips/blob/main/cip-0112/cip-0112.md): Canton Network Token Standard V2, including accounts, special accounts, and the event log.
- [JSON Ledger API](https://docs.digitalasset.com/build/3.5/explanations/json-api/index.html): encoding of party ids, contract ids, update ids, and Daml values.

## Changelog

- 2026-11-23: Initial draft.
