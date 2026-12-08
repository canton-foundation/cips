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

# Abstract

This CIP adds *time-locked vaults* to registries that implement the [CIP-0056](../cip-0056/cip-0056.md) Canton Network Token Standard,
and specifies their implementation for Canton Coin (CC).

A vault is defence in depth for asset owners.
The owner locks funds in a vault and chooses a *release delay* when creating it.
When the owner later requests that funds be released, the funds only become available after the release delay.
During the delay, the owner or a *watchtower* chosen by the owner can cancel the release, and the funds stay in the vault.
An attacker who steals the signing key of the owner party thus cannot move vaulted funds immediately.
The owner and their watchtowers get time to detect the release request, cancel it, and rotate the party's signing keys.

Registries bound the use of vaults with two parameters:

1. A **maximum release delay**, so that funds cannot be locked forever or for too long.
   The owner can always request an escape release that only they can cancel, so that no watchtower can keep the funds locked for longer.
2. A **minimum vault amount**, to avoid "dust" vaults whose management overhead exceeds their value.

All interaction with vaults happens through the existing token standard transfer APIs.
Vaults and vault requests are represented as transfers to a special *vault manager party*, whose memos specify the vault parameters and requests.
Any wallet that supports two-step transfers can thus use vaults without changes.

# Specification

The specification has three parts.
The [high-level specification](#high-level-specification) defines the functionality of vaults.
The [token standard interface](#token-standard-interface) specifies how registries expose vaults through the token standard transfer APIs.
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

Vaults protect against theft of the funds held by a party whose transaction signing keys are compromised.
In Canton the identity of a party is separate from the keys that sign its transactions:
the signing keys of an external party are set by a topology transaction authorized by the party's namespace key.
If the namespace key is kept offline (or in a decentralized namespace with a threshold of owners),
then the party can recover from the theft of a signing key by rotating that key.

Without vaults, the theft of a signing key leads to immediate loss of funds, as the attacker can transfer them before the key is rotated.
With vaults, the attacker cannot move vaulted funds directly.
They can at most request a release, which pays out to the owner party after the release delay.
The release delay gives the owner the time to detect the request, cancel it, and rotate the compromised key.

Note that while the attacker holds the key, they can sign any transaction as the owner,
including transactions that create contracts that carry the owner's authority beyond the key rotation.
After a key compromise, owners MUST therefore cancel all releases requested during the compromise
and review the contracts created with their authority before letting any release complete;
see [Residual Risks](#residual-risks).

Vaults protect against stolen signing keys only under these preconditions:

1. The owner is an external party whose transaction signing keys are distinct from its namespace key.
   Parties onboarded with a single key that serves as both namespace and signing key gain no protection,
   as the thief of that key can also rotate the keys and re-host the party.
   Wallets SHOULD NOT offer vaults to such parties.
2. The owner's namespace root key is kept offline, or the owner uses a decentralized namespace whose threshold the attacker cannot reach.
3. The release delay is longer than the time the owner needs to detect a release, cancel it, and bring the namespace key online to rotate the signing key on every synchronizer that hosts the party.
   Topology changes take effect after the topology change delay, and transactions that the attacker signed before then remain valid.

See the [Rationale](#rationale) for how this relates to Bitcoin vaults and for the residual risks.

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
If `W` sees a release request it was not told to expect, then it cancels the release and alerts `A`.

#### Automatic Vault Merging

Vaults are identified by their *vault key*.
The key consists of the registry admin, the owner, the instrument, the release delay, the watchtowers, and the vault state (locked, or releasing with its release time).
When a new vault is created with the same key as an existing locked vault, the registry SHOULD merge its amount into the existing vault.
This can be used to top up a vault.

Merging is best effort, as concurrent creations can result in separate vaults with the same key.
Registries MAY bound the number of vaults merged in a single transaction.
Creating a vault with amount `0.0` triggers the merging of existing vaults with the same key, and is exempt from the minimum vault amount.

#### Requesting a Release

The owner can request the release of the whole vault or of a part of it, and specifies the release time.
The release time MUST be at least the release delay in the future,
and at most the release delay plus 24 hours in the future.
The lower bound enforces the delay, despite Daml code not having access to the exact ledger time.
The upper bound protects against fat-finger mistakes.

The registry then splits off the released amount into a *releasing vault*.
For a partial release, both the remaining locked vault and the releasing vault MUST hold at least the minimum vault amount.

#### Owner Escape Release

A malicious or faulty watchtower could cancel every release, and thereby keep the funds locked forever.
To guarantee that funds are never locked for longer than the registry allows,
the owner can request an *escape release* instead of a normal release:

* Its release delay is the larger of the vault's release delay and the registry's current maximum release delay.
* Only the owner can cancel it.

The escape release does not weaken the protection against a stolen owner key:
the attacker still has to wait for at least the vault's release delay, and the owner can cancel the release and rotate the key in the meantime.
However, the owner must detect escape releases themselves, as their watchtowers cannot cancel them.
Watchtowers SHOULD alert the owner about any escape release.

Releasing vaults record whether they result from an escape release.

#### Release

At the release time, the funds of a releasing vault become available to the owner without further action.
Registries implement this by locking the holdings of a releasing vault with a lock that expires at the release time.
Wallets MUST treat holdings with expired locks as available funds, i.e., include them in the owner's available balance and use them as inputs to transfers.

Registries MAY archive releasing vaults after their release time to reclaim storage.

#### Cancelling a Release

Before the release time, the owner or any of the vault's watchtowers can cancel a releasing vault, except that only the owner can cancel escape releases.
The registry then relocks its funds without expiry, and merges them back into a locked vault with the same key (if one exists).
Cancelling always cancels the whole releasing vault.

The owner and the watchtowers can also *cancel all releases* of a vault: this cancels all releasing vaults with the given owner and parameters, regardless of their release time.
As for merging, registries MAY bound the number of releasing vaults cancelled per transaction.
This keeps the cost of the defence low, even if an attacker splits a vault into many partial releases.

Cancelling is exempt from the minimum vault amount, as it does not create additional vaults.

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
`A` then reviews the contracts created with their authority during the compromise, and archives any that the attacker could use, before releasing funds again.

##### Example: Partial Release

`A` informs `W` that they will request the release of 500k CC from the 2M CC vault of the previous examples, and requests it at `t0` with release time `t0 + 1 minute + 72 hours`.
Assuming the minimum vault amount is 10k CC, the result is:

* Vault with
  * owner: `A`
  * amount: 1.5M CC
  * release delay: 72 hours
  * watchtowers: `W`
* Releasing vault with
  * owner: `A`
  * amount: 500k CC
  * release delay: 72 hours
  * release time: `t0 + 1 minute + 72 hours`
  * watchtowers: `W`

After the release time, `A`'s wallet shows the 500k CC as available funds.

#### Changing Vault Parameters

The parameters of a vault (release delay and watchtowers) cannot be changed.
To change them, the owner releases the funds and creates a new vault.
This is intentional: any change to vault parameters that could weaken the protection must itself go through the release delay.

### Registry Bounds

Every registry that supports vaults sets, per instrument:

* **Maximum release delay**: an upper bound on the release delay of newly created vaults.
* **Minimum vault amount**: a lower bound on the amount of every vault created by an action that results in additional vaults.

The minimum vault amount is enforced when creating a vault and on both resulting vaults of a partial release.
Actions that consume at least one vault and result in a single vault are allowed to produce vaults below the minimum.
For example, it is always possible to release the whole amount, to cancel a release, or to top up a vault via merging,
even if the registry raised its minimum vault amount after the vault was created.

Registries MAY change their bounds at any time.
Changes only apply to subsequent actions:
the release delay of existing vaults stays as chosen when they were created.
Thus, after the registry lowers its maximum release delay, owners can still release funds from existing vaults within the maximum that applied when the vault was created.

Registries enforce their bounds on-ledger, and SHOULD document their current values for wallet providers and vault owners.

## Token Standard Interface

Registries expose vaults exclusively through the transfer APIs of the token standard,
i.e., through the `TransferFactory` and `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets that support two-step transfers can thus display vaults and act on them without changes,
and apps such as watchtowers integrate by reading and creating transfers.

### Encoding

All vault transfers have the *vault manager party* as their receiver:

* `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`

This party is not hosted by any participant. It only serves to identify vault transfers.

Vault parameters and requests are encoded both in the transfer's metadata and in its memo:

* Metadata keys are prefixed with `cip-XXXX/`.
* The memo (the value of the `splice.lfdecentralizedtrust.org/reason` metadata key) starts with `cip-XXXX/memo:`,
  followed by the same key-value pairs as in the metadata, without the prefix, written as `key=value` and separated by `&`.
  Requests MUST be given as a memo, as that is what wallets let users enter.
* Durations are given in microseconds, and times in microseconds since the Unix epoch, so that they round-trip exactly
  when copied from a displayed vault into a request.
* Watchtowers are given as a JSON list of party ids, e.g., `["W1","W2"]`.
  The key `vault-watchtowers` is omitted for vaults without watchtowers.
* Fields ending in `-info` contain a human-readable summary and are ignored in requests.

### Holdings

The funds of a vault are held in holdings of the owner that are locked with `holders = [admin]`.
The lock has no expiry for locked vaults, and `expiresAt = releaseTime` for releasing vaults.
The lock context is `cip-XXXX vault`.

### Vault Display

Every vault is a contract that implements the `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets thus display it as a pending transfer with:

* sender: `<owner>`
* receiver: the vault manager party
* amount: the vault amount
* input holdings: the locked holdings backing the vault
* memo: `cip-XXXX/memo:<vault-parameters>`

Locked vaults have these key-value pairs:

* `vault-status=locked`
* `vault-release-delay-micros=<release delay>`
* `vault-watchtowers=<watchtowers>` (only if the vault has watchtowers)
* `vault-release-delay-info="release takes <decimal> days"`

Releasing vaults have these key-value pairs:

* `vault-status=releasing`
* `vault-release-delay-micros=<release delay>`
* `vault-watchtowers=<watchtowers>` (only if the vault has watchtowers)
* `vault-release-time-micros=<release time>`
* `vault-escape-release=true` (only for escape releases)
* `vault-release-info="releasing at <release time in ISO 8601>"`

The accept, reject, and withdraw choices of vaults fail.

*Example:* A locked vault of 2M CC with a release delay of 72 hours is displayed as:

* sender: `A`
* receiver: the vault manager party
* amount: 2M CC
* memo: `cip-XXXX/memo:vault-status=locked&vault-release-delay-micros=259200000000&vault-release-delay-info="release takes 3.0 days"`

### Vault Requests

Vault requests are made by calling `TransferFactory_Transfer` with a transfer to the vault manager party, whose memo gives the request and its parameters.
Requests other than creating a vault ignore the transfer amount and return any input holdings unchanged.
Wallets SHOULD allow the amount `0.0` and not select input holdings in that case.

Requests other than creating a vault identify the targeted vault by its key:

* The owner is given by `target-vault-owner=<owner>`, which MAY be omitted when the sender is the owner.
* The vault parameters are given by the same key-value pairs as in the memo of the targeted vault, excluding the `-info` fields.
  They can be copied from that memo.

The result of a request is the resulting vault as a pending transfer instruction,
or a completed transfer if no vault results from it.

#### Creating a Vault

* sender: `<owner>`
* receiver: the vault manager party
* amount: `<amount to lock>`
* memo: `cip-XXXX/memo:`
  * `request=create-vault&`
  * `vault-release-delay-micros=<release delay>`
  * optionally `&vault-watchtowers=<watchtowers>`

*Example:* `A` creates a 2M CC vault with a release delay of 72 hours and watchtower `W` using this transfer:

* sender: `A`
* receiver: the vault manager party
* amount: 2M CC
* memo: `cip-XXXX/memo:request=create-vault&vault-release-delay-micros=259200000000&vault-watchtowers=["W"]`

#### Requesting a Release

* sender: `<owner>`
* receiver: the vault manager party
* amount: `<ignored>`
* executeBefore: the release time
* memo: `cip-XXXX/memo:`
  * `request=request-release&`
  * `release-amount=<amount to release>&`
  * `<key-value pairs of the targeted locked vault>`

The release time is given by the transfer's `executeBefore` field.
`executeBefore` minus the release delay MUST be in the future, and at most 24 hours in the future.

The owner requests an [escape release](#owner-escape-release) by sending the same transfer with `request=request-escape-release`.
Its release delay is then the escape release delay instead of the vault's release delay.

*Example:* `A` requests the release of 500k CC from a vault without watchtowers and a release delay of 72 hours, with release time `2030-01-04T00:00:00Z`:

* sender: `A`
* receiver: the vault manager party
* amount: 0.0 CC
* executeBefore: `2030-01-04T00:00:00Z`
* memo: `cip-XXXX/memo:request=request-release&release-amount=500000&vault-status=locked&vault-release-delay-micros=259200000000`

The request must be submitted before `2030-01-01T00:00:00Z`.
The result is a releasing vault that is displayed as:

* sender: `A`
* receiver: the vault manager party
* amount: 500k CC
* memo: `cip-XXXX/memo:vault-status=releasing&vault-release-delay-micros=259200000000&vault-release-time-micros=1893715200000000&vault-release-info="releasing at 2030-01-04T00:00:00Z"`

#### Cancelling a Release

* sender: `<owner or watchtower>`
* receiver: the vault manager party
* amount: `<ignored>`
* memo: `cip-XXXX/memo:`
  * `request=cancel-release&`
  * `<key-value pairs of the targeted releasing vault>`

To cancel all releases of a vault, send the same transfer with `request=cancel-all-releases` and without the `vault-release-time-micros` and `vault-escape-release` keys.
When sent by a watchtower, this cancels all releases except escape releases.

*Example:* `A`'s vault has watchtower `W`, and an attacker requested a release with release time `1893715200000000`.
`W` cancels it with this transfer:

* sender: `W`
* receiver: the vault manager party
* amount: 0.0 CC
* memo: `cip-XXXX/memo:request=cancel-release&target-vault-owner=A&vault-status=releasing&vault-release-delay-micros=259200000000&vault-watchtowers=["W"]&vault-release-time-micros=1893715200000000`

### Wallet and Watchtower Guidance

Wallets SHOULD:

* show vaults separately from other pending transfers, including their release delay and, for releasing vaults, their release time;
* offer input forms for vault requests, so that users need not type memos;
* warn owners before they choose a release delay that is shorter than the time they need to detect a stolen key and rotate it.

Watchtowers SHOULD subscribe to the creation of releasing vaults of the vaults they watch,
compare them against the releases the owner told them to expect, and cancel any other releases.
They SHOULD use "cancel all releases" when they see several unexpected releases of the same vault,
and alert the owner about every escape release.

## Canton Coin Implementation

The Amulet registry implements vaults for CC as follows.

### New Network Configuration Parameters

The `AmuletConfig` gets an optional vault configuration with these parameters, which can be changed by SV voting:

* `vaultMaximumReleaseDelay`: default 30 days.
* `vaultMinimumAmount`: default 10,000 CC.

Vaults can be created once SVs have voted to set the vault configuration.

### Implementation Approach

The implementation reuses the building blocks of the [`GovernanceLock` implementation](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml) of CIP-0127:

* Vaults are a new template that is signed by the DSO party and the owner, and that holds a `LockedAmulet` locked for the DSO party.
  Like governance locks, it uses the contract key consisting of all vault parameters to find and merge vaults with the same key, merging at most 20 vaults per transaction.
* Releasing splits the `LockedAmulet` into a locked part and a part whose lock expires at the release time, analogous to how unlocking a governance lock creates a vesting lock.
* The Amulet `TransferFactory` handles transfers to the vault manager party, in the same way it handles transfers to the governance lock manager party.
* SV automation archives releasing vaults after their release time, analogous to the archival of fully vested governance locks.

As for governance locks, all locking and unlocking happens through zero-fee transfers.

# Motivation

Stolen signing keys are one of the main causes of lost digital assets.
On Canton Network, a party whose signing key is stolen today can lose all its liquid holdings in a single transaction.
Key rotation does not help, because the attacker moves the funds before the theft is noticed.

Time-locked vaults add a second line of defence:
funds that the owner does not need for daily operations can be held such that moving them always takes a delay that the owner chooses.
This lets institutions and individuals hold large balances with a security model similar to that of cold storage, while keeping the funds on-ledger and visible in their wallet.

The feature belongs in the token standard, not in a single registry.
Owners want the same protection for all their assets, and wallets and watchtowers want to integrate with it once.
Canton Coin is the first instrument to implement it.

# Rationale

We optimized the design for the following priorities:

1. Protect against theft via stolen signing keys, without adding a way for anybody else to take the funds.
2. Keep vault semantics simple enough for owners to reason about and for any registry to implement.
3. Allow any wallet that supports two-step transfers to use vaults from day one.
4. Minimize the delivery cost by reusing the implementation of governance locks.

## Relation to Bitcoin Vaults

Vaults are a well-studied design in Bitcoin, e.g. [BIP-345 `OP_VAULT`](https://github.com/bitcoin/bips/blob/master/bip-0345.mediawiki).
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
| no cleanup needed after recovery (fresh identity) | cleanup needed: cancel all releases and review contracts created with the stolen key (same party) |

Assume the owner meets the [preconditions](#threat-model): their signing keys are distinct from the namespace key, and the namespace key is at least as well protected as the cold key of a Bitcoin recovery destination.
Then a Canton vault with watchtowers gives the core guarantee of a Bitcoin vault with recovery: the thief of the hot key cannot take the vaulted funds.
A malicious watchtower can delay a release by at most the escape release delay.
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

1. **Authority stored in contracts.** While holding the stolen key, the attacker can create contracts signed by the owner that let an attacker-controlled party act with the owner's authority later,
   e.g., long-lived transfer commands or delegations.
   Such contracts keep their authority after the key is rotated.
   If the owner lets a release complete while such a contract exists, the attacker can drain the released funds.
   Owners MUST cancel all releases requested during the compromise, and review and archive the contracts created with their authority before letting releases complete.
   Some contracts may not be archivable by the owner alone.
   In that case the funds should stay in the vault, which is possible because the owner can keep cancelling releases.
   A recovery to a fresh party would avoid this cleanup.
2. **Compromised namespace key or hosting participant.** If the attacker controls the owner party's namespace key, the owner cannot rotate keys and cannot recover the party.
   The same holds for local parties hosted on a compromised participant, which hold all keys of the party.
   Recovering a party from a compromised hosting participant requires changing its hosting, not just rotating a key.
   The watchtowers can still cancel every normal release, but not escape releases.
   If the legitimate owner still holds a valid signing key, they can keep cancelling escape releases, and the funds are frozen.
   Otherwise the attacker obtains the funds after the escape release delay.
   A Bitcoin vault would sweep them to the recovery destination instead.
   Vault owners SHOULD use external parties with an offline namespace root key or a decentralized namespace.
   They SHOULD be hosted with a confirmation threshold of at least two independent participants.
3. **Escape releases bypass watchtowers.** An attacker with the owner key can request an escape release, which watchtowers cannot cancel.
   The owner then has at least the escape release delay to detect it, cancel it, and rotate the key.
   This is the price of guaranteeing that no watchtower can keep funds locked forever.
4. **Delay shorter than response time.** The protection only works if the release delay is longer than the time the owner needs to detect a release, cancel it, bring the namespace key online, and rotate keys on every synchronizer hosting the party.
   Wallets SHOULD make this explicit when owners choose a release delay.
5. **Governance of the registry.** The registry admin enforces the locks.
   Owners trust the registry, as they do for all their holdings of its instruments.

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
* **Fixed maximum release delay without registry configuration:** different assets and jurisdictions have different needs.
  A per-registry, per-instrument maximum lets each registry decide, and lets SVs decide for CC.
* **Applying a lowered maximum release delay to existing vaults:** this would let a single governance decision cut the protection of all existing vaults without notice.
  Keeping the release delay chosen at creation is simpler to implement, and a lowered maximum still applies to all vaults once existing vaults have been released and recreated.
* **No owner escape release:** without it, a watchtower could keep funds locked forever, which defeats the purpose of the maximum release delay.
  The alternative of bounding the number of cancellations would let an attacker with the owner key exhaust them.
* **Cancelling only individual releases:** an attacker could split a vault into many partial releases, each of which a watchtower would need to cancel separately, paying traffic for each.
  Cancelling all releases of a vault at once keeps the cost of the defence low.
* **A separate memo field for the release time:** reusing the transfer's `executeBefore` field avoids an extra field, and wallets already let users set it.
* **No minimum vault amount:** every vault consumes storage on the registry's nodes.
  A minimum amount prevents dust vaults without restricting legitimate use.

# Reference Implementation

To be provided in the [Splice repository](https://github.com/canton-network/splice).

# Copyright

This CIP is licensed under [CC0-1.0: Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

# Changelog

* Dec 8, 2026: Initial draft created.
