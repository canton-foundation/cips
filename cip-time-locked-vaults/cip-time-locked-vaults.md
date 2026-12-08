<pre>
CIP: XXXX
Layer: Daml
Title: Time-Locked Vaults for Token Standard Registries
Author: Simon Meier @ Digital Asset
Status: Draft
Type: Standards Track
Created: Dec 8, 2026
License: CC0-1.0
Requires: CIP-0056
</pre>

TODO:
- align text to polishing changes
- remove the notion of a top-up as it is not relevant: in contrast to governance locks, the amount locked does not matter apart from the minimum amounts. The merging is thus a technical details that improves the implementation and UX.
- use separate sections for wallet and watchtower guidance
  - use a separate paragraph for the recommendation that registries and wallets consider operating a watchtower service, to make it more clear what's recommended
- reconsider whether release amounts are really necessary. It seems their ROI is not good enough.
- make watchtowers only observers of the release vaults, as that's the minimum required
- also adjust the Rationale to the change in the threat model
- review and compress the residual risks by focusing on the essence and ignoring technical details; split long paragraphs where helpful
- it seems to me that it's not necessary to focus on external parties for the value, check where we can just refer to parties, and where we need external parties
- sort the alternatives by importance, e.g., prioritize functional decisions higher than implementation details
  - consider grouping to make the long list more understandable
- by default use bold for emphasis. Use italic only when a lower level of emphasis is required.


# Abstract

This CIP specifies an extension for token standard registries to support **time-locked vaults** and requires Canton Coin (CC) to implement it.
Other token standard registries are encouraged to implement this extension to provide extra defence-in-depth for their asset owners.

Time-locked vaults work as follows:
the owner locks funds in a vault and chooses a **release delay** when creating it,
up to a **maximum release delay** that the registry sets per instrument, e.g., 30 days for CC.
When the owner later requests that funds be released, the funds only become available after the release delay.
During the delay, the owner or a **watchtower** chosen by the owner can cancel the release, and the funds stay in the vault.
An attacker who can sign as the owner party thus cannot move vaulted funds immediately,
whether they stole a signing key, gained access to the system that signs for the owner, or are an insider.
The owner and their watchtowers get time to detect the release request, cancel it, and cut off the attacker, e.g., by rotating the party's signing keys.

All interaction with vaults happens through the existing token standard transfer APIs.
Vaults and vault requests are represented as self-transfers of the owner, whose memos specify the vault parameters and requests.
Asset owners can thus use any wallet that supports two-step transfers to safeguard their assets in their registry's time-locked vaults.

# Motivation

On Canton Network today, whoever can get transactions signed as a party can transfer all of its liquid holdings in a single transaction.
Attackers gain this ability in several ways: by stealing a signing key,
by gaining access to the system that signs for the party without obtaining its keys,
or as insiders who abuse their signing access.
Such compromises are among the main causes of lost digital assets.
Cutting off the attacker, by rotating the key or closing the access, does not help, because the attacker moves the funds before the compromise is noticed.

Time-locked vaults add a second line of defence:
funds that the owner does not need for daily operations can be held such that moving them always takes a delay that the owner chooses.
During that delay, the owner and the watchtowers they choose can detect a release, cancel it, and cut off the attacker.
Against insiders, vaults also separate duties: signing as the owner only suffices to request a release, and watchtowers operated by other people can stop it.
This lets institutions and individuals hold large balances with a security model similar to that of cold storage, while keeping the funds on-ledger and visible in their wallet.

The feature belongs in the token standard, not in a single registry.
Owners want the same protection for all their assets, and wallets and watchtowers want to integrate with it once.
Canton Coin is the first registry to implement it.

# Specification

The specification has three parts.
The [high-level specification](#high-level-specification) defines the functionality of vaults.
The [token standard interface](#token-standard-interface) specifies how registries expose vaults through the token standard transfer APIs, and announce them through its metadata API.
The [Canton Coin implementation](#canton-coin-implementation) specifies the parameters and governance used for vaults of CC.

## High-Level Specification

### Terminology

* **Vault**: a holding of an instrument that is locked by its registry until it is released according to the rules of this CIP.
* **Vault owner**: the party that owns the funds in a vault.
* **Release delay**: the duration chosen by the owner when creating the vault. It determines how long a requested release takes.
* **Locked vault**: a vault whose funds are locked until a release is requested.
* **Releasing vault**: a vault for which a release was requested. Its funds become available to the owner at its *release time*, unless the release is cancelled first.
* **Watchtower**: a party chosen by the owner when creating the vault that can cancel releases on the owner's behalf.

### Threat Model

Vaults protect the funds of an owner party against an attacker who can get transactions signed as the owner, but cannot change the owner's keys or hosting.
Without vaults, such an attacker can transfer all of the owner's funds before the owner can react.
With vaults, the attacker cannot move vaulted funds directly.
They can at most request a release, which pays out to the owner after the release delay.
The release delay gives the owner and its watchtowers time to detect the request, cancel it, and cut off the attacker.
Cutting off the attacker leaves the party and its holdings unchanged, because in Canton the identity of a party is separate from the keys that sign its transactions:
the signing keys of an external party are set by topology transactions authorized by the party's namespace key.

Vaults protect against three classes of attacks, which differ in how the attacker gains the ability to sign and how the owner cuts it off:

1. **Stolen signing key.** The attacker obtains a copy of a transaction signing key of the owner.
   The owner uses its namespace key to replace the stolen signing key.
2. **Compromised signing access.** The attacker temporarily gains the ability to get transactions signed by the system that holds the owner's signing keys, but not the keys themselves,
   e.g., via stolen credentials, a compromised device or software component in the signing path, or by tricking approvers into signing.
   The owner closes this access, e.g., by revoking the credentials or replacing the compromised component.
   As the keys did not leak, no topology change is needed, which makes this recovery fast.
3. **Insider attack.** A person or system within the owner's organization, or at one of its service providers, legitimately can get transactions signed as the owner, and abuses this ability.
   Vaults separate the ability to *request* releases from the ability to let them complete:
   releases only complete if the watchtowers, operated by other people, do not cancel them.
   The owner revokes the insider's access, or rotates the keys the insider had access to.

In all three cases, the attacker can sign any transaction as the owner while the compromise lasts,
including transactions that create contracts that carry the owner's authority beyond the end of the compromise.
After a compromise, owners MUST therefore cancel all releases requested during the compromise
and review the contracts created with their authority during the compromise;
see [Residual Risks](#residual-risks).

Vaults provide this protection only under these preconditions:

1. **The namespace key is out of the attacker's reach.**
   The owner is an external party whose transaction signing keys are currently distinct from its namespace key.
   Its namespace root key is kept offline, or it uses a decentralized namespace whose threshold the attacker cannot reach.
   Access to its signing keys or to the system that signs for it, including the access of insiders, does not grant access to its namespace key.
   Otherwise the attacker can also change the keys and the hosting of the party, and the owner cannot regain control of the party.
   Watchtowers can still cancel every release, so the vaulted funds are frozen rather than stolen,
   but recovering them requires means outside the vaults specified in this CIP.
   Wallets SHOULD warn owners whose namespace key also signs transactions about this, and help them set up a separate signing key.
2. **The release delay exceeds the response time.**
   The release delay is longer than the time the owner needs to detect a release, cancel it, and cut off the attacker,
   which for a stolen key includes bringing the namespace key online and rotating the signing key on every synchronizer that hosts the party.
3. **The watchtowers are independent of the attacker.**
   The attacker, in particular an insider, controls neither the watchtowers nor the channel through which the owner tells its watchtowers which releases to expect.
   An insider that controls a watchtower can still freeze the funds, but not take them.
   For vaults without watchtowers, protection against insiders rests entirely on the owner detecting and cancelling the release in time.

See the [Rationale](#rationale) for how this relates to vaults on other chains and for the residual risks.

### Vault Lifecycle

#### Creation

Vaults are created by their owner.
The owner specifies:

* the instrument and the amount to lock;
* the release delay, which MUST be positive and at most the registry's [maximum release delay](#registry-bounds);
* optionally, a list of watchtowers.

The amount MUST be at least the registry's [minimum vault amount](#registry-bounds).
The funds are taken from the owner's holdings, which the owner provides as inputs.

Watchtowers are observers of the vault, so that they can monitor it.
They can cancel releases, but they cannot request releases or send the funds anywhere.
Releases always pay out to the owner.
Watchtowers are thus never trusted with the *safety* of the funds, but they are trusted with the *liveness* of releases:
a malicious watchtower can cancel every release and thereby freeze the funds.
Using watchtowers is optional, and owners SHOULD only choose watchtowers they trust to stay live.

##### Example: Creating a Vault with a Watchtower

Owner `A` holds 2M CC and uses watchtower service `W`.
`A` creates the following vault:

* Vault with
  * owner: `A`
  * amount: 2M CC
  * release delay: 72 hours
  * watchtowers: `W`

`W` sees every release request on this vault.
`A` tells `W` out of band which releases to expect, e.g., via a confirmation in `W`'s app.
If `W` sees a release request it was not told to expect, then it alerts `A` and, as agreed with `A`, cancels the release.

#### Requesting a Release

The owner can request the release of the whole vault or of a part of it, and specifies the release time.
The release time MUST be at least the release delay in the future,
and at most the release delay plus 24 hours in the future.
The lower bound enforces the delay.
The upper bound protects against fat-finger mistakes that put the release time too far into the future.

The registry then splits off the released amount into a *releasing vault*,
which MUST hold at least the [minimum release amount](#registry-bounds).
For a partial release, the remaining locked vault MUST hold at least the [minimum vault amount](#registry-bounds).

#### Release

At the release time, the funds of a releasing vault become available to the owner without further action.
Registries implement this by locking the holdings of a releasing vault with a lock that expires at the release time.
Wallets MUST treat holdings with expired locks as available funds, i.e., include them in the owner's available balance and use them as inputs to transfers.

Registries MAY archive releasing vaults after their release time to reclaim storage.

#### Cancelling a Release

Before the release time, the owner or any of the vault's watchtowers can cancel a releasing vault.
The registry then relocks its funds without expiry, and merges them back into a locked vault with the same [vault key](#automatic-vault-merging) (if one exists).
Cancelling always cancels the whole releasing vault.
If an attacker splits a vault into many partial releases, the watchtower can cancel all of them in a single transaction.

Cancelling is exempt from the minimum vault and release amounts, as it does not create additional vaults.

##### Example: Detecting and Cancelling a Malicious Release

Continuing the [watchtower example](#example-creating-a-vault-with-a-watchtower),
assume an attacker steals the signing key of `A` and, at time `t0`, requests the release of 2M CC with release time `t0 + 1 minute + 72 hours`.
The result is:

* Releasing vault with
  * owner: `A`
  * amount: 2M CC
  * release delay: 72 hours
  * release time: `t0 + 1 minute + 72 hours`
  * watchtowers: `W`

`W` was not told to expect this release.
A few seconds later, `W` cancels it and alerts `A`.
The vault is locked again.
The attacker can request the release again, and `W` cancels it again.
Meanwhile `A` uses their offline namespace key to replace the stolen signing key.
From then on, the attacker can no longer act as `A`.
`A` then cancels any remaining releases requested during the compromise, reviews the contracts created with their authority during the compromise, and archives all unexpected ones.

#### Changing Vault Parameters

The parameters of a vault (release delay and watchtowers) cannot be changed.
To change them, the owner releases the funds and creates a new vault.
This is intentional: any change to vault parameters that could weaken the protection must itself go through the release delay.

#### Automatic Vault Merging

Vaults are identified by their *vault key*.
The key consists of the registry admin, the owner, the instrument, the release delay, the sorted and deduplicatd list of watchtowers, and the vault state (locked, or releasing with its release time).
When a new vault is created with the same key as an existing locked vault, the registry SHOULD merge its amount into the existing vault.

Merging is best effort, as concurrent creations can result in separate vaults with the same key.
Registries MAY bound the number of vaults merged in a single transaction.

### Registry Bounds

Every registry that supports vaults sets, per instrument:

* **Maximum release delay**: an upper bound on the release delay of newly created vaults.
  It bounds the time from a release request to the funds becoming available, unless the release is cancelled by the owner or one of the watchtowers they chose.
  It protects owners from locking funds for longer than the registry considers reasonable for its instrument, e.g., by a typo in the release delay.
* **Minimum vault amount**: a lower bound on the amount of locked vaults.
  Locked vaults can live forever and consume storage on the registry's nodes for all that time.
  The minimum avoids "dust" vaults whose management overhead exceeds their value.
* **Minimum release amount**: a lower bound on the amount of releasing vaults.
  Releasing vaults are short-lived, as registries archive them after their release time, and every release request costs its submitter traffic.
  The minimum release amount can thus be lower than the minimum vault amount; it prevents splitting a vault into dust releases,
  which would burden watchtowers with many cancellations.

These minimum amounts are enforced as follows:

- The minimum vault amount is enforced when creating a vault and on the remaining locked vault of a partial release.
- The minimum release amount is enforced on every the releasing vault of a partial release.
- Actions that consume at least one vault and result in a single vault are allowed to produce vaults below these minimums.
  For example, it is always possible to release the whole amount, to cancel a release, or to top up a vault via merging,
  even if the registry raised its minimums after the vault was created.

Registries MAY change their bounds at any time.
Changes only apply to subsequent actions:
the release delay of existing vaults stays as chosen when they were created.
Thus, after the registry lowers its maximum release delay, owners can still release funds from existing vaults within the maximum that applied when the vault was created.

Registries enforce their bounds on-ledger, and publish their current values per instrument via the [token metadata API](#discovery).

## Token Standard Interface

Registries expose vaults through the transfer APIs of the token standard,
i.e., through the `TransferFactory` and `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets that support two-step transfers can thus display vaults and act on them without changes,
and apps such as watchtowers integrate by reading and creating transfers.

### Discovery

Registries announce per instrument whether they support vaults, and with which bounds,
via a new optional `timeLockedVaults` field of the `Instrument` schema of the token metadata API (`splice-api-token-metadata-v1`) of CIP-0056:

```json
"timeLockedVaults": {
  "maxReleaseDelayHours": "720",
  "minVaultAmount": "10000",
  "minReleaseAmount": "1"
}
```

All values are decimal numbers encoded as strings, like the `totalSupply` of an instrument.
The presence of the field signals that the instrument supports vaults.
Wallets SHOULD only offer vaults for instruments that have this field, and SHOULD use its values to validate vault requests before submitting them.
The field is backwards compatible: existing clients ignore it.

### Self-Transfers with a Vault Memo

Vaults and vault requests are represented as *self-transfers* of the owner, i.e., transfers whose sender and receiver are both the owner.
They are identified by their memo, i.e., the value of the `splice.lfdecentralizedtrust.org/reason` metadata key, which starts with `cip-XXXX/memo:`.
Registries that implement time-locked vaults MUST treat every self-transfer with such a memo as a vault request, and MUST reject all other transfers with such a memo.

The memo encodes the vault parameters and requests, as the memo is what wallets let users enter and display.
Every memo follows the same rules:

1. It starts with the prefix `cip-XXXX/memo:`.
2. It continues with `key=value` pairs, joined by `&`. There is no `&` directly after the prefix.
3. The keys appear in the order that the template of the request or vault lists them.
4. It contains no spaces or line breaks.

Values use these formats:

| Value         | Format                                                                 | Example                  |
|---------------|------------------------------------------------------------------------|--------------------------|
| Amount        | A plain decimal number, without commas, spaces, or units               | `500000.0`                 |
| Release delay | A plain decimal number of hours                                        | `72.0`, `0.5`              |
| Time          | ISO 8601 in UTC, ending in `Z`                                         | `2030-01-04T00:00:00Z`   |
| Watchtowers   | A JSON list of full party ids                                          | `["W1::1220…","W2::1220…"]` |

Registries display release delays and times in the shortest form that represents them exactly,
so that values copied from a displayed vault into a request identify that vault.
Decimals always have at least one decimal `0` to distinguish them from Int values.
The key `vault-watchtowers` is omitted for vaults without watchtowers.

### Holdings

The funds of a vault are held in holdings of the owner that are locked with `holders = [admin]`.
The lock has no expiry for locked vaults, and `expiresAt = releaseTime` for releasing vaults.
The lock context is `cip-XXXX vault`.

### Vaults

Every vault is a contract that implements the `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets thus display it as a pending transfer with:

* sender: `<owner>`
* receiver: `<owner>`
* amount: the vault amount
* input holdings: the locked holdings backing the vault
* memo: one of the templates below

The memo of a vault lists the vault's state first, followed by its parameters.

**Memo of a locked vault:**

```
cip-XXXX/memo:vault-status=locked&vault-release-delay-hours=<release delay>&vault-watchtowers=<watchtowers>
```

**Memo of a releasing vault:**

```
cip-XXXX/memo:vault-status=releasing&vault-release-time=<release time>&vault-release-delay-hours=<release delay>&vault-watchtowers=<watchtowers>
```

A releasing vault keeps the release delay and watchtowers of the vault it was released from.
They are part of the [vault key](#automatic-vault-merging), so that a cancelled release merges back into the locked vault it came from.

*Example:* A locked vault of 2M CC with a release delay of 72 hours and watchtower `W` is displayed as:

* sender: `A`
* receiver: `A`
* amount: 2000000 CC
* memo: `cip-XXXX/memo:vault-status=locked&vault-release-delay-hours=72&vault-watchtowers=["W"]`

#### Choices and Status

The choices of the `TransferInstruction` interfaces have this effect on vaults:

| Choice                                               | Locked vault | Releasing vault                                       |
|------------------------------------------------------|--------------|-------------------------------------------------------|
| Accept (V1 and V2)                                   | fails        | fails                                                 |
| Withdraw (V1 and V2)                                 | fails        | fails                                                 |
| Reject (V1), by the owner                            | fails        | [cancels the release](#release-cancellation)          |
| Reject (V2), by the owner or one of the watchtowers  | fails        | [cancels the release](#release-cancellation)          |

The interface views report:

* status (V1): `TransferPendingInternalWorkflow`.
* `executeBefore`: the maximum time for a locked vault, and the release time for a releasing vault.
* `expiresAt` (V2): empty for a locked vault, and the release time for a releasing vault.
* `availableActions` (V2): empty for a locked vault, and `TIA_Reject` with `[[owner], [W1], ..., [Wn]]` for a releasing vault with watchtowers `W1` to `Wn`.

Wallets SHOULD NOT offer to accept or withdraw a vault.
Wallets that only support `TransferInstructionV1` may still offer these actions to the owner, as the owner is both sender and receiver of the vault.
Such attempts fail without effect.

### Vault Requests

Vault requests are made by calling `TransferFactory_Transfer` with a self-transfer whose memo gives the request and its parameters.
The `executeBefore` of a request is an ordinary deadline for the request, as for any other transfer.
Requests that do not lock additional funds ignore the transfer amount and return any input holdings unchanged.
Wallets SHOULD allow the amount `0` and not select input holdings in that case.

The result of a request is the resulting vault, as a pending transfer instruction.

| Action               | Who sends it               | Amount             | How                                                       |
|----------------------|----------------------------|--------------------|-----------------------------------------------------------|
| Create a vault       | Owner                      | The amount to lock | [Vault creation request](#vault-creation-request)        |
| Top up a vault       | Owner                      | The amount to add  | [Vault creation request](#vault-creation-request) with the parameters of the existing vault |
| Merge vaults         | Owner                      | `0`                | [Vault creation request](#vault-creation-request) with the parameters of the existing vaults |
| Request a release    | Owner                      | `0`                | [Release request](#release-request)                       |
| Cancel a release     | Owner or a watchtower      | n/a                | [Reject the releasing vault](#release-cancellation)       |

#### Vault Creation Request

**Memo template:**

```
cip-XXXX/memo:request=create-vault&vault-release-delay-hours=<release delay>&vault-watchtowers=<watchtowers>
```

| Key                         | Value                                                                                      |
|-----------------------------|--------------------------------------------------------------------------------------------|
| `request`                   | `create-vault`                                                                             |
| `vault-release-delay-hours` | The release delay in hours. It must be positive and at most the maximum release delay.     |
| `vault-watchtowers`         | Optional. The watchtowers of the vault.                                                    |

A creation request with the same parameters as an existing locked vault tops it up, as the new vault is [merged](#automatic-vault-merging) into the existing one.
A creation request with amount `0` creates no new vault, and only merges existing locked vaults with the given parameters.
It fails if no such vault exists.

*Example:* `A` creates a 2M CC vault with a release delay of 72 hours and watchtower `W` using this transfer:

* sender: `A`
* receiver: `A`
* amount: 2000000 CC
* memo: `cip-XXXX/memo:request=create-vault&vault-release-delay-hours=72&vault-watchtowers=["W"]`

#### Release Request

**Memo template:**

```
cip-XXXX/memo:request=request-release&release-amount=<amount>&release-time=<time>&<memo of the locked vault, without its prefix>
```

| Key              | Value                                                                                                     |
|------------------|-----------------------------------------------------------------------------------------------------------|
| `request`        | `request-release`                                                                                         |
| `release-amount` | The amount to release. To release the whole vault, use the full vault amount.                             |
| `release-time`   | The release time. It must be at least the release delay in the future when the registry processes the request, and at most the release delay plus 24 hours in the future. |
| `vault-status`, `vault-release-delay-hours`, `vault-watchtowers` | Copied from the memo of the locked vault.                 |

The easiest way to build the memo is to copy the memo of the locked vault,
and to insert `request=request-release&release-amount=<amount>&release-time=<time>&` directly after the prefix.

*Example:* `A` requests the release of 500k CC from the vault above, with release time `2030-01-04T00:00:00Z`:

* sender: `A`
* receiver: `A`
* amount: 0 CC
* memo: `cip-XXXX/memo:request=request-release&release-amount=500000&release-time=2030-01-04T00:00:00Z&vault-status=locked&vault-release-delay-hours=72&vault-watchtowers=["W"]`

The registry must process the request between `2029-12-31T00:00:00Z` and `2030-01-01T00:00:00Z`.
The result is a releasing vault that is displayed as:

* sender: `A`
* receiver: `A`
* amount: 500000 CC
* memo: `cip-XXXX/memo:vault-status=releasing&vault-release-time=2030-01-04T00:00:00Z&vault-release-delay-hours=72&vault-watchtowers=["W"]`

### Release Cancellation

Releases are cancelled by rejecting the transfer instruction representing the releasing vault:

* The owner, as the receiver of the self-transfer, can use the reject choice of either `TransferInstructionV1` or `TransferInstructionV2`.
* Watchtowers use the reject choice of `TransferInstructionV2` with themselves as the actor.

A watchtower that sees several unexpected releases can reject all of them in a single transaction,
e.g., using the `BatchingUtility` template of the
[`splice-util-token-standard-wallet`](https://github.com/canton-network/splice/tree/main/daml/splice-util-token-standard-wallet) package.
Using it is not required.

### Wallet and Watchtower Guidance

Wallets SHOULD show vaults separately from other pending transfers and from ordinary self-transfers, offer input forms for vault requests, and warn owners against release delays shorter than the time they need to detect a compromise and cut off the attacker.
Wallets SHOULD validate vault requests against the registry bounds [published by the registry](#discovery) before submitting them.

Watchtowers SHOULD alert the owner about every release request.
They MAY additionally cancel releases automatically according to a policy agreed with the owner,
e.g., cancel all releases that the owner did not announce to them beforehand.

Watchtowers act through the reject choice of the registry's vault contracts.
The participant hosting a watchtower MUST thus keep its vetted packages up to date with the registry's, as otherwise the watchtower's cancellations fail.
Registry and wallet operators already run such infrastructure, and are thus in a good position to offer watchtower services.

## Canton Coin Implementation

The Amulet registry implements vaults for CC as follows.

### New Network Configuration Parameters

The `AmuletConfig` gets a vault configuration with these parameters, which can be changed by SV voting:

* `vaultMaximumReleaseDelay`: default 30 days (720 hours).
* `vaultMinimumAmount`: default 10,000 CC.
* `vaultMinimumReleaseAmount`: default 1 CC.

Vaults are available as soon as the SVs upgrade to the Splice version implementing this CIP.
As Daml upgrades require new fields to be optional, the configuration is an optional field of `AmuletConfig`, and the defaults apply while it is not set.
The Scan app serves the current values in the `timeLockedVaults` field of CC's instrument metadata.

### Implementation Approach

The implementation reuses the building blocks of the [`GovernanceLock` implementation](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml) of CIP-0127:

* Vaults are a new template that is signed by the DSO party and the owner, and that holds a `LockedAmulet` locked for the DSO party.
  Like governance locks, it uses the contract key consisting of all vault parameters to find and merge vaults with the same key, merging at most 20 vaults per transaction.
* Releasing splits the `LockedAmulet` into a locked part and a part whose lock expires at the release time, analogous to how unlocking a governance lock creates a vesting lock.
* The Amulet `TransferFactory` handles self-transfers with a vault memo as vault requests.
  It already rejects ordinary transfers whose memo starts with a `cip-<number>/memo:` prefix, so vault requests cannot be confused with ordinary self-transfers.
* SV automation archives releasing vaults after their release time, analogous to the archival of fully vested governance locks.

Explorers that read the `/v2/updates` stream and the active contract set of the Scan API do not get interface views.
They read vaults from the new vault template directly.

# Rationale

We optimized the design for the following priorities:

1. Protect against theft by anybody who can sign as the owner, e.g., via stolen signing keys, compromised signing access, or insider access, without adding a way for anybody else to take the funds.
2. Keep vault semantics simple for owners to reason about and for any registry to implement.
3. Allow any wallet that supports two-step transfers to use vaults from day one.

## Relation to Bitcoin Vaults

Vaults are a well-studied design in Bitcoin.
They were introduced by [Möser, Eyal, and Sirer (2016)](https://maltemoeser.de/paper/covenants.pdf) as an application of covenants.
[Revault](https://arxiv.org/abs/2005.11776) implements them on today's Bitcoin using presigned transactions, with watchtowers that broadcast a cancel transaction during the delay.
Native support was proposed in [BIP-345 `OP_VAULT`](https://github.com/bitcoin/bips/blob/master/bip-0345.mediawiki), which was withdrawn in 2025 in favor of the more general covenant opcode
[BIP-443 `OP_CHECKCONTRACTVERIFY`](https://github.com/bitcoin/bips/blob/master/bip-0443.mediawiki), which is still a draft.
Deployed Bitcoin wallets such as [Liana](https://github.com/wizardsardine/liana) instead offer timelocked recovery paths, which protect against key loss rather than key theft.

A Bitcoin vault works as follows:

1. Spending from the vault first requires a *trigger* transaction, authorized by a hot *trigger key*.
   The trigger commits to the final destination, which can only be paid after a timelock.
2. Before the timelock ends, a *recovery* transaction can sweep the funds to a *recovery destination* fixed when the vault was created.
   Recovery can be authorized by a watchtower's *recovery-authorization key*, which can only send funds to the recovery destination.
3. The recovery destination is cold storage, whose key is never online.

The recovery destination is needed in Bitcoin because a key *is* the identity there.
Once the trigger key is stolen, the funds can never return to an identity that the attacker does not control.
They must move to a different identity, i.e. the recovery destination.

Canton separates identity from keys.
A release always pays out to the owner party, and the owner party survives the theft of its signing key,
as long as its namespace key can authorize a key rotation.
The roles thus map as follows:

| Bitcoin vault                          | Canton vault                                                                          |
|----------------------------------------|----------------------------------------------------------------------------------------|
| hot trigger key                        | signing key of the owner party                                                         |
| timelock                               | release delay                                                                          |
| watchtower with recovery-auth key      | watchtower                                                                             |
| recovery sweep to cold destination     | cancel the release, then rotate the stolen signing key using the cold namespace key    |
| cold key of the recovery destination   | namespace key of the owner party, kept offline or in a decentralized namespace        |
| destination committed at trigger time  | not needed: releases always pay the owner                                              |
| no cleanup needed after recovery (fresh identity) | cleanup needed: cancel releases and review contracts created with the stolen key (same party) |

Assume the owner meets the [preconditions](#threat-model): their signing keys are distinct from the namespace key, and the namespace key is at least as well protected as the cold key of a Bitcoin recovery destination.
Then a Canton vault with watchtowers gives the core guarantee of a Bitcoin vault with recovery: the thief of the hot key cannot take the vaulted funds.
A malicious watchtower can freeze the funds, but it cannot take them.
Cancel plus rotation keeps the funds with the owner instead of moving them to a separate party.
This avoids managing a second identity, and holdings stay where wallets and accounting expect them.

The price is that Canton recovery is not terminal the way a Bitcoin sweep is.
The party survives the compromise, so the owner must clean up what the attacker did with its authority.
In Bitcoin, the stolen key's identity is simply abandoned.
We consider this acceptable because the cleanup is needed anyway: after a key compromise the owner must also review the effects on their liquid holdings and on other contracts.
A recovery party protects only the vaulted funds.

We therefore do not include a recovery party in this CIP.
A recovery party can be added in a backwards-compatible way, as an optional vault parameter, should a concrete need arise.

### Residual Risks

The mapping above has these limits:

1. **Authority stored in contracts.** While being able to sign as the owner, the attacker can create contracts signed by the owner that let an attacker-controlled party act with the owner's authority later.
   Such contracts keep their authority after the attacker is cut off.
   If the owner lets a release complete while such a contract exists, the attacker can drain the released funds.
   The set of such contracts is limited: transactions of the owner can only use packages vetted by its hosting participants,
   so the attacker can only create contracts of templates that these participants vetted.
   Owners and their wallets thus know which templates to review: those that delegate the owner's authority,
   e.g., the `TransferCommand` contracts of CC, which let a delegate transfer the owner's CC until their expiry.
   Owners MUST cancel all releases requested during the compromise, and archive such contracts before letting releases complete.
   Some contracts may not be archivable by the owner alone.
   In that case the funds should stay in the vault, which is possible because the owner can keep cancelling releases.
   A recovery to a fresh party would avoid this cleanup.
2. **Compromised namespace key or hosting participant.** If the attacker controls the owner party's namespace key, the owner cannot rotate keys and cannot recover the party.
   The same holds for local parties hosted on a compromised participant, which hold all keys of the party.
   Recovering a party from a compromised hosting participant requires changing its hosting, not just rotating a key.
   The watchtowers can still cancel every release, so the funds are frozen, not stolen.
   A Bitcoin vault would sweep them to the recovery destination instead.
   Vault owners SHOULD use external parties with an offline namespace root key or a decentralized namespace.
   They SHOULD be hosted with a confirmation threshold of at least two independent participants.
3. **Malicious watchtowers.** A watchtower can cancel every release, and thereby keep the funds locked for longer than the maximum release delay, possibly forever.
   It cannot take the funds.
   Bitcoin's recovery-authorization keys carry a similar griefing risk, though a Bitcoin vault always ends with the funds in the owner's cold storage.
   Owners accept this risk when they choose to use watchtowers.
4. **Delay shorter than response time.** The protection only works if the release delay is longer than the time the owner needs to detect a release, cancel it, and cut off the attacker,
   which for a stolen key means bringing the namespace key online and rotating keys on every synchronizer hosting the party.
   Wallets SHOULD make this explicit when owners choose a release delay.
5. **Governance of the registry.** The registry admin enforces the locks.
   Owners trust the registry, as they do for all their holdings of its instruments.

## Related Designs on Ethereum

No Ethereum standard specifies delayed withdrawals with cancellation; ERC-4626 "Tokenized Vaults" are unrelated yield-bearing vaults.
The closest designs are smart-account modules:
the [Zodiac Delay Modifier](https://github.com/zodiaceco/zodiac-modifier-delay) for Safe queues transactions for a cooldown period during which the account can veto them,
and social recovery wallets such as [Argent](https://www.argent.xyz/) and the draft [ERC-7093](https://eips.ethereum.org/EIPS/eip-7093) let guardians rotate the owner key after a delay that the owner can cancel.
Time-locked vaults combine both ideas: a delay on spending, and key rotation to recover the owner account.
They do so at the registry level, so that they work for externally signed parties and any wallet that supports two-step transfers, without a smart-account layer.

## Alternatives Considered

* **Dedicated Daml interfaces and off-ledger API for vaults:** a vault-specific API would give wallets and apps typed access to vaults.
  However, it requires every wallet to integrate a new API before owners can use vaults, and it doubles the API surface that registries must implement and maintain.
  The governance locks of [CIP-0127](../cip-0127/cip-0127.md) started out with both a compatibility mode and planned dedicated interfaces, and ended up using the token standard transfer APIs only.
  We follow that experience.
* **Custom controllers given as sets of sets of parties:** this would allow, e.g., requiring a co-signer for every release, or a quorum of watchtowers to cancel.
  It requires proposals that collect the votes of several controllers, with their own expiry and display rules.
  Owner-controlled releases with a list of individual watchtowers cover the core use case at a fraction of the complexity.
  Custom controllers can be added later as optional vault parameters.
* **Recovery party fixed at vault creation:** a direct copy of the Bitcoin design.
  The watchtowers could sweep a vault into a locked "pending recovery" contract that a recovery party accepts later.
  This additionally covers compromised namespace keys and hosting participants, and avoids the cleanup of authority stored in contracts.
  However it requires owners to manage a second party, and adds a third vault state with its own requests.
  See [Relation to Bitcoin Vaults](#relation-to-bitcoin-vaults) for why we consider cancel plus key rotation sufficient.
* **Linear vesting over the release delay:** this would allow an attacker to take part of the funds before the owner reacts, and it requires a pull-based withdrawal step.
  Releasing all funds at the end of the delay is simpler and better aligned with the purpose of vaults.
* **Mutable vault parameters:** letting owners change the release delay or watchtowers in place would require a delay for every change that weakens the protection.
  Releasing and creating a new vault achieves the same effect with the existing mechanisms.
* **Transferring vaults between owners:** transferring vaulted funds is a release followed by a transfer.
  A direct transfer would need its own protection against stolen keys.
* **Releasing to a third party:** a release request could name a receiver other than the owner, saving the follow-up transfer.
  However, a malicious release that is not cancelled in time would then be a loss, not a return of the funds to the owner,
  and the protection would rest on detection within the release delay alone instead of also on key rotation.
  Owner-only releases keep the guarantee that an attacker who can sign as the owner cannot take vaulted funds.
* **Fixed maximum release delay without registry configuration:** different assets and jurisdictions have different needs.
  A per-registry, per-instrument maximum lets each registry decide, and lets SVs decide for CC.
* **Applying a lowered maximum release delay to existing vaults:** this would let a single governance decision cut the protection of all existing vaults without notice.
  Keeping the release delay chosen at creation is simpler to implement, and a lowered maximum still applies to all vaults once existing vaults have been released and recreated.
* **Owner escape release:** the owner could request a release with the registry's maximum release delay that watchtowers cannot cancel.
  This would bound the griefing by malicious watchtowers, but it would also let an attacker with the owner key bypass the watchtowers.
  As watchtowers are optional and chosen by the owner, we prefer the simpler logic of letting watchtowers cancel every release.
* **Transfers to a special lock manager party:** the governance locks of CIP-0127 represent locks as transfers to an unhosted special party.
  Self-transfers avoid introducing such a party, and they let owners cancel releases with the reject choice of both `TransferInstructionV1` and `TransferInstructionV2`, as they are the receiver.
* **A dedicated action to cancel all releases of a vault:** this would protect watchtowers against an attacker that splits a vault into many partial releases.
  However it is difficult to implement under Daml's UTXO semantics, and it is no better than rejecting all the releasing vaults in a single transaction.
* **A separate request to cancel a release:** rejecting the transfer instruction that represents the releasing vault reuses an action that wallets already support.
* **The transfer's `executeBefore` as the release time of a release request:** this would avoid a memo key.
  However, the token standard defines `executeBefore` as the deadline for executing a transfer, and wallets fill it with a default that users rarely change.
  A memo key keeps the request self-contained and consistent with the other vault parameters.
* **Durations and times in microseconds:** these round-trip exactly, but they are hard to read and to edit.
  Release delays in decimal hours and times in ISO 8601 are readable, and still round-trip exactly as registries display them in their exact shortest form.
* **No minimum vault amount:** every vault consumes storage on the registry's nodes.
  A minimum amount prevents dust vaults without restricting legitimate use.
* **A single minimum for both locked and releasing vaults:** releasing vaults are short-lived and paid for by the traffic of their requester.
  A separate, lower minimum release amount lets owners release small amounts for daily operations, while still preventing dust releases.
* **Documenting registry bounds off-ledger only:** wallets need the bounds to validate requests and to decide whether to offer vaults at all.
  Publishing them via the token metadata API lets wallets support vaults for every registry without registry-specific configuration.

# Reference Implementation

To be provided in the [Splice repository](https://github.com/canton-network/splice).

# Copyright

This CIP is licensed under [CC0-1.0: Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

# Changelog

* Dec 8, 2026: Initial draft created.
