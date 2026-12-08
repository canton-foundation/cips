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
During the delay, a set of *cancel controllers* chosen by the owner can cancel the release, and the funds stay in the vault.
An attacker who steals the signing key of the owner party thus cannot move vaulted funds immediately.
The owner and their watchtowers get time to detect the release request, cancel it, and rotate the party's signing keys.

Registries bound the use of vaults with two parameters:

1. A **maximum release delay**, so that funds cannot be locked forever or for too long.
   The owner can always request an escape release that completes after at most this delay, so that no controller can keep the funds locked for longer.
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
* **Release controllers**: the parties that can request a release of funds from a vault.
* **Cancel controllers**: the parties that can cancel a pending release.
* **Watchtower**: a service that monitors vaults on behalf of the owner and acts as a cancel controller.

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
* optionally, custom release controllers and cancel controllers.

The amount MUST be at least the registry's [minimum vault amount](#registry-bounds).
The funds are taken from the owner's holdings, which the owner provides as inputs.

#### Controllers

By default, the owner controls both requesting and cancelling a release.
The owner can specify custom controllers for each of these two actions when creating the vault.
They are given as a non-empty set of non-empty sets of parties.
The action happens once all parties in any one of these sets authorize it.
All controllers are observers of the vault, so that they can monitor it.

The two kinds of controllers serve different purposes:

* **Release controllers** decide who can start moving funds out of the vault.
  Requiring several parties to authorize a release (e.g., `{owner, co-signer}`) means an attacker has to steal more keys before the delay even starts.
* **Cancel controllers** decide who can stop a release.
  Adding a watchtower (e.g., `{owner} | {watchtower}`) allows a third party to cancel suspicious releases without holding any authority over the funds.

Neither kind of controller can send the funds anywhere other than to the vault owner.
Controllers are never trusted with the *safety* of the funds.
Their power over the *liveness* of releases is bounded by the [owner escape release](#owner-escape-release):
no party other than the owner can keep the funds locked for longer than the registry's maximum release delay.

##### Vault Proposals

Controllers can authorize an action jointly in a single transaction,
or one after the other, each in their own transaction:

1. A controller *proposes* the action. This creates a *vault proposal* that records the proposer's approval.
2. The other controllers *accept* or *reject* the proposal. The proposers can withdraw it.
3. The proposal is executed as soon as all parties of one controller set have accepted it.
   It is rejected once all proposers have rejected it, or once every controller set contains a party that rejected it.

A proposal whose actors already form a full controller set executes immediately.
Thus vaults with default controllers never create proposals.

Vault proposals expire, so that pending proposals do not accumulate.
Release proposals expire after the registry's maximum time-to-live for transfer instructions,
or at their release delay start time if that is earlier.
Cancel proposals expire at the release time of the releasing vault they target.

##### Example: Creating a Vault with a Watchtower

Owner `A` holds 2M CC and uses watchtower service `W`.
`A` creates the following vault:

* Vault with
  * owner: `A`
  * amount: 2M CC
  * release delay: 72 hours
  * release controllers: `{A}`
  * cancel controllers: `{A} | {W}`

`W` sees every release request on this vault, as it is an observer of the vault.
`A` tells `W` out of band which releases to expect, e.g., via a confirmation in `W`'s app.
If `W` sees a release request it was not told to expect, then it cancels the release and alerts `A`.

#### Automatic Vault Merging

Vaults are identified by their *vault key*.
The key consists of the registry admin, the owner, the instrument, the release delay, the release and cancel controllers, and the vault state (locked, or releasing with its release time).
When a new vault is created with the same key as an existing locked vault, the registry SHOULD merge its amount into the existing vault.
This can be used to top up a vault.

Merging is best effort, as concurrent creations can result in separate vaults with the same key.
Registries MAY bound the number of vaults merged in a single transaction.
Creating a vault with amount `0.0` triggers the merging of existing vaults with the same key, and is exempt from the minimum vault amount.

#### Requesting a Release

The release controllers can request the release of the whole vault or of a part of it.
The registry then splits off the released amount into a *releasing vault* with:

* release time = release delay start time + effective release delay

where

* the *release delay start time* is given by the proposer. It MUST be in the future when the release is executed,
  which rules out backdating despite Daml code not having access to the exact ledger time.
  It MUST be at most 24 hours in the future for vaults with default release controllers, to protect against fat-finger mistakes.
  For vaults with custom release controllers, it MAY be up to 90 days in the future, so that there is enough time to collect the votes of all controllers.
* the *effective release delay* is the minimum of the vault's release delay and the registry's maximum release delay,
  where a lowered maximum only takes effect as specified in [Registry Bounds](#registry-bounds).

For a partial release, both the remaining locked vault and the releasing vault MUST hold at least the minimum vault amount.

#### Owner Escape Release

Custom release controllers can refuse to release, and custom cancel controllers can cancel every release.
To guarantee that funds are never locked for longer than the registry allows,
the owner can always request an *escape release* on their own, independently of the release controllers:

* Its release delay is the registry's current maximum release delay, irrespective of the vault's release delay.
* Its release delay start time MUST be at most 24 hours in the future.
* It can only be cancelled by those sets of cancel controllers that include the owner.
  If no such set exists, it cannot be cancelled.

The escape release does not weaken the protection against a stolen owner key:
the attacker still has to wait for the maximum release delay, and the owner can cancel the release (if they are a cancel controller) and rotate the key in the meantime.
It does however allow an attacker with the owner key to bypass a co-signer in the release controllers, at the cost of the longer delay.
Owners who want a co-signer to be required for every release SHOULD choose a cancel controller set that contains only the owner and the co-signer.

Releasing vaults record whether they result from an escape release.

#### Release

At the release time, the funds of a releasing vault become available to the owner without further action.
Registries implement this by locking the holdings of a releasing vault with a lock that expires at the release time.
Wallets MUST treat holdings with expired locks as available funds, i.e., include them in the owner's available balance and use them as inputs to transfers.

Registries MAY archive releasing vaults after their release time to reclaim storage.

#### Cancelling a Release

Before the release time, the cancel controllers can cancel a releasing vault.
The registry then relocks its funds without expiry, and merges them back into a locked vault with the same key (if one exists).
Cancelling always cancels the whole releasing vault.

Cancel controllers can also *cancel all releases* of a vault: this cancels all releasing vaults with the given owner and parameters, regardless of their release time.
As for merging, registries MAY bound the number of releasing vaults cancelled per transaction.
This keeps the cost of the defence low, even if an attacker splits a vault into many partial releases.

Cancelling is exempt from the minimum vault amount, as it does not create additional vaults.

##### Example: Detecting and Cancelling a Malicious Release

Continuing the [watchtower example](#example-creating-a-vault-with-a-watchtower),
assume an attacker steals the signing key of `A` and, at time `t0`, requests the release of 2M CC with release delay start time `t0 + 1 minute`.
The result is:

* Releasing vault with
  * owner: `A`
  * amount: 2M CC
  * release delay: 72 hours
  * release time: `t0 + 1 minute + 72 hours`
  * release controllers: `{A}`
  * cancel controllers: `{A} | {W}`

`W` was not told to expect this release.
A few seconds later, `W` cancels it and alerts `A`.
The vault is locked again.
The attacker can request the release again, and `W` cancels it again.
Meanwhile `A` uses their offline namespace key to replace the stolen signing key.
From then on, the attacker can no longer act as `A`.
`A` then reviews the contracts created with their authority during the compromise, and archives any that the attacker could use, before releasing funds again.

Note that `W` cannot steal the funds, because it can only cancel releases.
Releases always pay out to `A`.

##### Example: Partial Release

`A` owns this vault:

* Vault with
  * owner: `A`
  * amount: 2M CC
  * release delay: 72 hours
  * release controllers: `{A}`
  * cancel controllers: `{A} | {W}`

`A` informs `W` that they will request the release of 500k CC, and then requests it at `t0` with release delay start time `t0 + 1 minute`.
Assuming the minimum vault amount is 10k CC, the result is:

* Vault with
  * owner: `A`
  * amount: 1.5M CC
  * release delay: 72 hours
  * release controllers: `{A}`
  * cancel controllers: `{A} | {W}`
* Releasing vault with
  * owner: `A`
  * amount: 500k CC
  * release delay: 72 hours
  * release time: `t0 + 1 minute + 72 hours`
  * release controllers: `{A}`
  * cancel controllers: `{A} | {W}`

After the release time, `A`'s wallet shows the 500k CC as available funds.

#### Changing Vault Parameters

The parameters of a vault (release delay and controllers) cannot be changed.
To change them, the owner releases the funds and creates a new vault.
This is intentional: any change to vault parameters that could weaken the protection must itself go through the release delay.

### Registry Bounds

Every registry that supports vaults sets, per instrument:

* **Maximum release delay**: an upper bound on the release delay.
  Together with the [owner escape release](#owner-escape-release), it bounds the time from the owner deciding to release funds to the funds becoming available,
  unless the owner themselves cancels the release.
* **Minimum vault amount**: a lower bound on the amount of every vault created by an action that results in additional vaults.

The minimum vault amount is enforced when creating a vault and on both resulting vaults of a partial release.
Actions that consume at least one vault and result in a single vault are allowed to produce vaults below the minimum.
For example, it is always possible to release the whole amount, to cancel a release, or to top up a vault via merging,
even if the registry raised its minimum vault amount after the vault was created.

Registries MAY change their bounds at any time.
Changes apply as follows:

* A lower maximum release delay applies to releases from existing vaults only once the previous maximum release delay has passed since the change.
  Owners thus get at least the protection they chose as advance notice of the change, and the bound still takes effect.
  Registries SHOULD announce such changes to vault owners.
* A higher maximum release delay only applies to newly created vaults, as the release delay of existing vaults does not change.
* A higher minimum vault amount applies to all subsequent creations and partial releases.

Registries enforce their bounds on-ledger, and SHOULD document their current values for wallet providers and vault owners.

## Token Standard Interface

Registries expose vaults exclusively through the transfer APIs of the token standard,
i.e., through the `TransferFactory` and `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets that support two-step transfers can thus display vaults and act on them without changes,
and apps such as watchtowers integrate by reading and creating transfers.

### Encoding

All vault transfers have the *vault manager party* as their sender or receiver:

* `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`

This party is not hosted by any participant. It only serves to identify vault transfers.

Vault parameters and requests are encoded both in the transfer's metadata and in its memo:

* Metadata keys are prefixed with `cip-XXXX/`.
* The memo (the value of the `splice.lfdecentralizedtrust.org/reason` metadata key) starts with `cip-XXXX/memo:`,
  followed by the same key-value pairs as in the metadata, without the prefix, written as `key=value` and separated by `&`.
  Requests MUST be given as a memo, as that is what wallets let users enter.
* Durations are given in microseconds, and times in microseconds since the Unix epoch, so that they round-trip exactly
  when copied from a displayed vault into a request.
  Only the release delay start time is given in ISO 8601 format, as users enter it.
* Controllers are given as JSON lists of lists of party ids, e.g., `[["A"],["W"]]`.
  The keys `vault-release-controllers` and `vault-cancel-controllers` are omitted for default controllers.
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
* `vault-release-controllers=<controllers>` (only for custom release controllers)
* `vault-cancel-controllers=<controllers>` (only for custom cancel controllers)
* `vault-release-delay-info="release takes <decimal> days"`

Releasing vaults have these key-value pairs:

* `vault-status=releasing`
* `vault-release-delay-micros=<release delay>`
* `vault-release-controllers=<controllers>` (only for custom release controllers)
* `vault-cancel-controllers=<controllers>` (only for custom cancel controllers)
* `vault-release-time-micros=<release time>`
* `vault-escape-release=true` (only for escape releases)
* `vault-release-info="releasing at <release time in ISO 8601>"`

The accept, reject, and withdraw choices of vaults fail.
In `TransferInstructionV2`, the `availableActions` of a vault list
`TIA_Custom "cip-XXXX/request-release"` with the release controllers for locked vaults,
and `TIA_Custom "cip-XXXX/cancel-release"` with the cancel controllers for releasing vaults.

*Example:* A locked vault of 2M CC with a release delay of 72 hours is displayed as:

* sender: `A`
* receiver: the vault manager party
* amount: 2M CC
* memo: `cip-XXXX/memo:vault-status=locked&vault-release-delay-micros=259200000000&vault-release-delay-info="release takes 3.0 days"`

### Vault Requests

Vault requests are made by calling `TransferFactory_Transfer` with a transfer to the vault manager party, whose memo gives the request and its parameters.
Requests other than creating a vault ignore the transfer amount and return any input holdings unchanged.
Wallets SHOULD allow the amount `0.0` and not select input holdings in that case.

Release and cancel requests identify the targeted vault by its key:

* The owner is given by `target-vault-owner=<owner>`, which MAY be omitted when the sender is the owner.
* The vault parameters are given by the same key-value pairs as in the memo of the targeted vault, excluding the `-info` fields.
  They can be copied from that memo.

Requests MAY be sent by any controller of the requested action.
The transfer instruction returned by the request is:

* the resulting vault, if the request completed and resulted in a vault, or
* the resulting vault proposal, if the sender alone does not form a full controller set, or
* none, as a completed transfer, otherwise.

#### Creating a Vault

* sender: `<owner>`
* receiver: the vault manager party
* amount: `<amount to lock>`
* memo: `cip-XXXX/memo:`
  * `request=create-vault&`
  * `vault-release-delay-micros=<release delay>`
  * optionally `&vault-release-controllers=<controllers>`
  * optionally `&vault-cancel-controllers=<controllers>`

*Example:* `A` creates a 2M CC vault with a release delay of 72 hours and watchtower `W` as an additional cancel controller using this transfer:

* sender: `A`
* receiver: the vault manager party
* amount: 2M CC
* memo: `cip-XXXX/memo:request=create-vault&vault-release-delay-micros=259200000000&vault-cancel-controllers=[["A"],["W"]]`

#### Requesting a Release

* sender: `<release controller>`
* receiver: the vault manager party
* amount: `<ignored>`
* memo: `cip-XXXX/memo:`
  * `request=request-release&`
  * `release-amount=<amount to release>&`
  * `release-delay-start-time=<start time in ISO 8601>&`
  * `<key-value pairs of the targeted locked vault>`

The owner requests an [escape release](#owner-escape-release) by sending the same transfer with `request=request-escape-release`.

*Example:* `A` requests the release of 500k CC from a vault with default controllers and a release delay of 72 hours, starting the delay at `2030-01-01T00:00:00Z`:

* sender: `A`
* receiver: the vault manager party
* amount: 0.0 CC
* memo: `cip-XXXX/memo:request=request-release&release-amount=500000&release-delay-start-time=2030-01-01T00:00:00Z&vault-status=locked&vault-release-delay-micros=259200000000`

The result is a releasing vault that is displayed as:

* sender: `A`
* receiver: the vault manager party
* amount: 500k CC
* memo: `cip-XXXX/memo:vault-status=releasing&vault-release-delay-micros=259200000000&vault-release-time-micros=1893715200000000&vault-release-info="releasing at 2030-01-04T00:00:00Z"`

#### Cancelling a Release

* sender: `<cancel controller>`
* receiver: the vault manager party
* amount: `<ignored>`
* memo: `cip-XXXX/memo:`
  * `request=cancel-release&`
  * `<key-value pairs of the targeted releasing vault>`

To cancel all releases of a vault, send the same transfer with `request=cancel-all-releases` and without the `vault-release-time-micros` and `vault-escape-release` keys.

*Example:* `A`'s vault has cancel controllers `[["A"],["W"]]`, and an attacker requested a release with release time `1893715200000000`.
The watchtower `W` cancels it with this transfer:

* sender: `W`
* receiver: the vault manager party
* amount: 0.0 CC
* memo: `cip-XXXX/memo:request=cancel-release&target-vault-owner=A&vault-status=releasing&vault-release-delay-micros=259200000000&vault-cancel-controllers=[["A"],["W"]]&vault-release-time-micros=1893715200000000`

`W` alone forms a cancel controller set, so the cancellation executes immediately.

### Vault Proposals

Vault proposals implement the `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets display them as pending transfers with:

* sender: `<first proposer>`
* receiver: `<owner>`
* amount: the amount affected by the request
* memo: `cip-XXXX/memo:request=accept-to-<request>&<request parameters>&<key-value pairs of the targeted vault>`, e.g., `request=accept-to-request-release&...`

Controllers vote using the `TransferInstructionV2` accept and reject choices, and proposers withdraw the proposal using the withdraw choice.
The `availableActions` of a proposal list the controller sets that can still accept or reject it.
Wallets that only support `TransferInstructionV1` display proposals, but cannot vote on them.

### Wallet and Watchtower Guidance

Wallets SHOULD:

* show vaults separately from other pending transfers, including their release delay and, for releasing vaults, their release time;
* offer input forms for vault requests, so that users need not type memos;
* warn owners before they choose a release delay that is shorter than the time they need to detect a stolen key and rotate it.

Watchtowers SHOULD subscribe to the creation of releasing vaults and vault proposals whose cancel controllers include them,
compare them against the releases the owner told them to expect, and cancel any other releases.
Watchtowers SHOULD use "cancel all releases" when they see several unexpected releases of the same vault.

## Canton Coin Implementation

The Amulet registry implements vaults for CC as follows.

### New Network Configuration Parameters

The `AmuletConfig` gets an optional vault configuration with these parameters, which can be changed by SV voting:

* `vaultMaximumReleaseDelay`: default 30 days.
* `vaultMinimumAmount`: default 10,000 CC.

Vaults can be created once SVs have voted to set the vault configuration.

### Implementation Approach

The implementation reuses the building blocks of the [`GovernanceLock` implementation](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml) of CIP-0127,
including the support for custom controllers built on the [`locking/m2` branch](https://github.com/canton-network/splice-sv-fa-locking/tree/locking/m2):

* Vaults are a new template that is signed by the DSO party and the owner, and that holds a `LockedAmulet` locked for the DSO party.
  Like governance locks, it uses the contract key consisting of all vault parameters to find and merge vaults with the same key, merging at most 20 vaults per transaction.
* Releasing splits the `LockedAmulet` into a locked part and a part whose lock expires at the release time, analogous to how unlocking a governance lock creates a vesting lock.
* Custom controllers reuse `Splice.GovernanceLock.Controllers`, and vault proposals reuse the generic proposal and voting flow of `Splice.GovernanceLock.Proposal`.
* The memo encoding and parsing reuse `Splice.Util.Memo`.
* The Amulet `TransferFactory` handles transfers to the vault manager party, in the same way it handles transfers to the governance lock manager party.
* SV automation archives releasing vaults after their release time, analogous to the archival of fully vested governance locks.

As for governance locks, all locking and unlocking happens through zero-fee transfers.

## Delivery Plan

1. **CC vaults:** implement vaults for CC, including the configuration parameters and SV automation.
   This builds on the custom controller support for governance locks, and can be delivered once that has landed.
2. **Wallet and watchtower integrations:** led by wallet providers and watchtower operators.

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
| hot trigger key                        | signing key of a release controller                                                    |
| timelock                               | release delay                                                                          |
| watchtower with recovery-auth key      | watchtower as cancel controller                                                        |
| recovery sweep to cold destination     | cancel the release, then rotate the stolen signing key using the cold namespace key    |
| cold key of the recovery destination   | namespace key of the owner party, kept offline or in a decentralized namespace        |
| destination committed at trigger time  | not needed: releases always pay the owner                                              |
| no cleanup needed after recovery (fresh identity) | cleanup needed: cancel all releases and review contracts created with the stolen key (same party) |

Assume the owner meets the [preconditions](#threat-model): their signing keys are distinct from the namespace key, and the namespace key is at least as well protected as the cold key of a Bitcoin recovery destination.
Then a Canton vault with cancel controllers gives the core guarantee of a Bitcoin vault with recovery: the thief of the hot key cannot take the vaulted funds.
A thief of the watchtower key can delay a release by at most the registry's maximum release delay, because the owner can always use the [escape release](#owner-escape-release).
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

1. **Authority stored in contracts.** While holding the stolen key, the attacker can create contracts signed by the owner that let an attacker-controlled party act with the owner's authority later.
   Examples are long-lived transfer commands or delegations, and vault proposals the owner already approved.
   Such contracts keep their authority after the key is rotated.
   If the owner lets a release complete while such a contract exists, the attacker can drain the released funds.
   Owners MUST cancel all releases requested during the compromise, withdraw pending proposals, and review and archive the contracts created with their authority before letting releases complete.
   Some contracts may not be archivable by the owner alone.
   In that case the funds should stay in the vault, which is possible because the owner can keep cancelling releases.
   A recovery to a fresh party would avoid this cleanup.
2. **Compromised namespace key or hosting participant.** If the attacker controls the owner party's namespace key, the owner cannot rotate keys and cannot recover the party.
   The same holds for local parties hosted on a compromised participant, which hold all keys of the party.
   Recovering a party from a compromised hosting participant requires changing its hosting, not just rotating a key.
   The cancel controllers can still cancel every release, so the funds are frozen, not stolen.
   A Bitcoin vault would sweep them to the recovery destination instead.
   Vault owners SHOULD use external parties with an offline namespace root key or a decentralized namespace.
   They SHOULD be hosted with a confirmation threshold of at least two independent participants.
3. **Malicious cancel controllers.** A cancel controller can cancel every normal release, but not the owner's escape releases, unless it is in a cancel controller set together with the owner.
   It thus delays the release by at most the registry's maximum release delay, and it cannot take the funds.
   Owners SHOULD only choose cancel controllers they trust to stay live.
4. **Delay shorter than response time.** The protection only works if the release delay is longer than the time the owner needs to detect a release, cancel it, bring the namespace key online, and rotate keys on every synchronizer hosting the party.
   Wallets SHOULD make this explicit when owners choose a release delay.
5. **Governance of the registry.** The registry admin enforces the locks, and can change the maximum release delay.
   Delaying the effect of a lower maximum (see [Registry Bounds](#registry-bounds)) gives owners notice, but owners still trust the registry, as they do for all their holdings of its instruments.

## Alternatives Considered

* **Dedicated Daml interfaces and off-ledger API for vaults:** a vault-specific API would give wallets and apps typed access to vaults.
  However, it requires every wallet to integrate a new API before owners can use vaults, and it doubles the API surface that registries must implement and maintain.
  The governance locks of [CIP-0127](../cip-0127/cip-0127.md) started out with both a compatibility mode and planned dedicated interfaces, and ended up using the token standard transfer APIs only.
  We follow that experience.
* **Recovery party fixed at vault creation:** a direct copy of the Bitcoin design.
  The cancel controllers could sweep a vault into a locked "pending recovery" contract that a recovery party accepts later.
  This additionally covers compromised namespace keys and hosting participants, and avoids the cleanup of authority stored in contracts.
  However it requires owners to manage a second party, and adds a third vault state with its own requests.
  See [Relation to Bitcoin Vaults](#relation-to-bitcoin-vaults) for why we consider cancel plus key rotation sufficient.
* **Linear vesting over the release delay:** this would allow an attacker to take part of the funds before the owner reacts, and it requires a pull-based withdrawal step.
  Releasing all funds at the end of the delay is simpler and better aligned with the purpose of vaults.
* **Mutable vault parameters:** letting owners change the release delay or controllers in place would require a delay for every change that weakens the protection.
  Releasing and creating a new vault achieves the same effect with the existing mechanisms.
* **Transferring vaults between owners:** transferring vaulted funds is a release followed by a transfer.
  A direct transfer would need its own protection against stolen keys.
* **Fixed maximum release delay without registry configuration:** different assets and jurisdictions have different needs.
  A per-registry, per-instrument maximum lets each registry decide, and lets SVs decide for CC.
* **Grandfathering the release delay of existing vaults when the maximum is lowered:**
  this would let a registry's past configuration lock funds for longer than its current policy allows.
  Applying a lower maximum immediately would however let a single governance decision remove the protection of all vaults without notice.
  Applying it after the previous maximum has passed keeps the bound effective and gives owners notice.
* **No owner escape release:** without it, custom release or cancel controllers could keep funds locked forever, which defeats the purpose of the maximum release delay.
  The alternative of bounding the number of cancellations would let an attacker with the owner key exhaust them.
* **Cancelling only individual releases:** an attacker could split a vault into many partial releases, each of which a watchtower would need to cancel separately, paying traffic for each.
  Cancelling all releases of a vault at once keeps the cost of the defence low.
* **No minimum vault amount:** every vault consumes storage on the registry's nodes.
  A minimum amount prevents dust vaults without restricting legitimate use.

# Reference Implementation

To be provided as part of the [Delivery Plan](#delivery-plan) in the [Splice repository](https://github.com/canton-network/splice).

# Copyright

This CIP is licensed under [CC0-1.0: Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

# Changelog

* Dec 8, 2026: Initial draft created.
