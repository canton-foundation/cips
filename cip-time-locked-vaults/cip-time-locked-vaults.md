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
- specify how wallets can discover whether a registry supports vaults
  - and how they communicate the vault params; one option: extend the metadata API to communicate optional time lock vault params, and have these params also signal that the vaults are supported
  - make it clear that the limits are per instrument
- call out max delay in abstract
- review precondition in threat model: not sure whether parties onboarded in this way are the problem, or whether it is parties that have not added a separate signing key; also not clear why they gain no protection, as using a watchtower allows at least cancellation. That said: definite recovery requires means outside the vault infrastructure specified in this CIP.
- add a separate lower bound for the release amount, as it's traffic cost guards largely guards against abuse
- add short sentence to bounds, so they are motivated
- improve duration specification to make them human-readable and editable. hours for release delay seems like the better option
- consider why release-delay is required for releasing vaults
- compare the text here to the governance locks docs in the cf-docs (most recent main) and adapt the description of the interface to the improved version in the docs where helpful; consider doing an intermediate step of listing the differences and deciding which to solve
- call out that watchtower vetting state must be up to date; and registry and wallet operators are in a good position to offer operating a watchtower service
- investigat the option of allowing a release to a third-party, i.e., a release transfer

# Abstract

This CIP specifies an extension for token standard registries to support **time-locked vaults** and requires Canton Coin (CC) to implement it.
Other token standard registries are encouraged to implement this extension to provide extra defence-in-depth for their asset owners.

Time-locked vaults work as follows:
the owner locks funds in a vault and chooses a **release delay** when creating it.
When the owner later requests that funds be released, the funds only become available after the release delay.
During the delay, the owner or a **watchtower** chosen by the owner can cancel the release, and the funds stay in the vault.
An attacker who steals the signing key of the owner party thus cannot move vaulted funds immediately.
The owner and their watchtowers get time to detect the release request, cancel it, and rotate the party's signing keys.

All interaction with vaults happens through the existing token standard transfer APIs.
Vaults and vault requests are represented as self-transfers of the owner, whose memos specify the vault parameters and requests.
Asset owners can thus use any wallet that supports two-step transfers to safeguard their assets in their registry's time-locked vaults.

# Motivation

Stolen signing keys are one of the main causes of lost digital assets.
On Canton Network, a party whose signing key is stolen today can lose all its liquid holdings in a single transaction.
Key rotation does not help, because the attacker moves the funds before the theft is noticed.

Time-locked vaults add a second line of defence:
funds that the owner does not need for daily operations can be held such that moving them always takes a delay that the owner chooses.
This lets institutions and individuals hold large balances with a security model similar to that of cold storage, while keeping the funds on-ledger and visible in their wallet.

The feature belongs in the token standard, not in a single registry.
Owners want the same protection for all their assets, and wallets and watchtowers want to integrate with it once.
Canton Coin is the first registry to implement it.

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
The release delay gives the owner and its watchtowers the time to detect the request, cancel it, and rotate the compromised key.

Note that while the attacker holds the key, they can sign any transaction as the owner,
including transactions that create contracts that carry the owner's authority beyond the key rotation.
After a key compromise, owners MUST therefore cancel all releases requested during the compromise
and review the contracts created with their authority before;
see [Residual Risks](#residual-risks).

Vaults protect against stolen signing keys only under these preconditions:

1. The owner is an external party whose transaction signing keys are distinct from its namespace key.
   Parties onboarded with a single key that serves as both namespace and signing key gain no protection,
   as the thief of that key can also rotate the keys and re-host the party.
   Wallets SHOULD NOT offer vaults to such parties.
2. The owner's namespace root key is kept offline, or the owner uses a decentralized namespace whose threshold the attacker cannot reach.
3. The release delay is longer than the time the owner needs to detect a release, cancel it, and bring the namespace key online to rotate the signing key on every synchronizer that hosts the party.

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
If `W` sees a release request it was not told to expect, then it cancels the release and alerts `A`.

#### Requesting a Release

The owner can request the release of the whole vault or of a part of it, and specifies the release time.
The release time MUST be at least the release delay in the future,
and at most the release delay plus 24 hours in the future.
The lower bound enforces the delay, despite Daml code not having access to the exact ledger time.
The upper bound protects against fat-finger mistakes.

The registry then splits off the released amount into a *releasing vault*.
For a partial release, both the remaining locked vault and the releasing vault MUST hold at least the minimum vault amount.

#### Release

At the release time, the funds of a releasing vault become available to the owner without further action.
Registries implement this by locking the holdings of a releasing vault with a lock that expires at the release time.
Wallets MUST treat holdings with expired locks as available funds, i.e., include them in the owner's available balance and use them as inputs to transfers.

Registries MAY archive releasing vaults after their release time to reclaim storage.

#### Cancelling a Release

Before the release time, the owner or any of the vault's watchtowers can cancel a releasing vault.
The registry then relocks its funds without expiry, and merges them back into a locked vault with the same key (if one exists).
Cancelling always cancels the whole releasing vault.
If an attacker splits a vault into many partial releases, the watchtower can cancel all of them in a single transaction.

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

#### Changing Vault Parameters

The parameters of a vault (release delay and watchtowers) cannot be changed.
To change them, the owner releases the funds and creates a new vault.
This is intentional: any change to vault parameters that could weaken the protection must itself go through the release delay.

#### Automatic Vault Merging

Vaults are identified by their *vault key*.
The key consists of the registry admin, the owner, the instrument, the release delay, the watchtowers, and the vault state (locked, or releasing with its release time).
When a new vault is created with the same key as an existing locked vault, the registry SHOULD merge its amount into the existing vault.

Merging is best effort, as concurrent creations can result in separate vaults with the same key.
Registries MAY bound the number of vaults merged in a single transaction.

### Registry Bounds

Every registry that supports vaults sets, per instrument:

* **Maximum release delay**: an upper bound on the release delay of newly created vaults.
  It bounds the time from a release request to the funds becoming available, unless the release is cancelled by the owner or one of the watchtowers they chose.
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

Registries expose vaults through the transfer APIs of the token standard,
i.e., through the `TransferFactory` and `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets that support two-step transfers can thus display vaults and act on them without changes,
and apps such as watchtowers integrate by reading and creating transfers.

### Encoding

Vaults and vault requests are represented as *self-transfers* of the owner, i.e., transfers whose sender and receiver are both the owner.
They are identified by their memo, which starts with `cip-XXXX/memo:`.
Registries that implement time-locked vaults MUST treat every self-transfer with such a memo as a vault request, and MUST reject all other transfers with such a memo.

Vault parameters and requests are encoded both in the transfer's memo:

* The memo (the value of the `splice.lfdecentralizedtrust.org/reason` metadata key) starts with `cip-XXXX/memo:`,
  followed by the same key-value pairs as in the metadata, without the prefix, written as `key=value` and separated by `&`.
  Requests MUST be given as a memo, as that is what wallets let users enter.
* Durations are given in microseconds, and times in microseconds since the Unix epoch, so that they round-trip exactly
  when copied from a displayed vault into a request.
* Watchtowers are given as a JSON list of party ids, e.g., `["W1","W2"]`.
  The key `vault-watchtowers` is omitted for vaults without watchtowers.

### Holdings

The funds of a vault are held in holdings of the owner that are locked with `holders = [admin]`.
The lock has no expiry for locked vaults, and `expiresAt = releaseTime` for releasing vaults.
The lock context is `cip-XXXX vault`.

### Vault Display

Every vault is a contract that implements the `TransferInstruction` interfaces of `TransferInstructionV1` and `TransferInstructionV2`.
Wallets thus display it as a pending transfer with:

* sender: `<owner>`
* receiver: `<owner>`
* amount: the vault amount
* input holdings: the locked holdings backing the vault
* memo: `cip-XXXX/memo:<vault-parameters>`

Locked vaults have these key-value pairs:

* `vault-status=locked`
* `vault-release-delay-micros=<release delay>`
* `vault-watchtowers=<watchtowers>` (only if the vault has watchtowers)

Releasing vaults have these key-value pairs:

* `vault-status=releasing`
* `vault-release-delay-micros=<release delay>`
* `vault-watchtowers=<watchtowers>` (only if the vault has watchtowers)
* `vault-release-time-micros=<release time>`

The accept and withdraw choices of vaults fail.
The reject choice [cancels a release](#release-cancellation); it fails for locked vaults.
Wallets that only support `TransferInstructionV1` may offer the owner to accept or withdraw a vault, as the owner is both sender and receiver; these actions fail without effect.

REVIEW: make this ^^ paragraph more clear

*Example:* A locked vault of 2M CC with a release delay of 72 hours is displayed as:

* sender: `A`
* receiver: `A`
* amount: 2M CC
* memo: `cip-XXXX/memo:vault-status=locked&vault-release-delay-micros=259200000000`

### Vault Requests

Vault requests are made by calling `TransferFactory_Transfer` with a self-transfer whose memo gives the request and its parameters.
Release requests ignore the transfer amount and return any input holdings unchanged.
Wallets SHOULD allow the amount `0.0` and not select input holdings in that case.

Release requests identify the targeted vault of the owner by the same key-value pairs as in the memo of the targeted vault.
They can be copied from that memo.

The result of a request is the resulting vault, as a pending transfer instruction.

#### Vault Creation Request

* sender: `<owner>`
* receiver: `<owner>`
* amount: `<amount to lock>`
* memo: `cip-XXXX/memo:`
  * `request=create-vault&`
  * `vault-release-delay-micros=<release delay>`
  * optionally `&vault-watchtowers=<watchtowers>`

*Example:* `A` creates a 2M CC vault with a release delay of 72 hours and watchtower `W` using this transfer:

* sender: `A`
* receiver: `A`
* amount: 2M CC
* memo: `cip-XXXX/memo:request=create-vault&vault-release-delay-micros=259200000000&vault-watchtowers=["W"]`

#### Release Request

* sender: `<owner>`
* receiver: `<owner>`
* amount: `<ignored>`
* executeBefore: the release time
* memo: `cip-XXXX/memo:`
  * `request=request-release&`
  * `release-amount=<amount to release>&`
  * `<key-value pairs of the targeted locked vault>`

The release time is given by the transfer's `executeBefore` field.
`executeBefore` minus the release delay MUST be in the future, and at most 24 hours in the future.

*Example:* `A` requests the release of 500k CC from a vault without watchtowers and a release delay of 72 hours, with release time `2030-01-04T00:00:00Z`:

* sender: `A`
* receiver: `A`
* amount: 0.0 CC
* executeBefore: `2030-01-04T00:00:00Z`
* memo: `cip-XXXX/memo:request=request-release&release-amount=500000&vault-status=locked&vault-release-delay-micros=259200000000`

The request must be submitted before `2030-01-01T00:00:00Z`.
The result is a releasing vault that is displayed as:

* sender: `A`
* receiver: `A`
* amount: 500k CC
* memo: `cip-XXXX/memo:vault-status=releasing&vault-release-delay-micros=259200000000&vault-release-time-micros=1893715200000000`

### Release Cancellation

Releases are cancelled by rejecting the releasing vault:

* The owner, as the receiver of the self-transfer, can use the reject choice of either `TransferInstructionV1` or `TransferInstructionV2`.
* Watchtowers use the reject choice of `TransferInstructionV2` with themselves as the actor.
  The `availableActions` of a releasing vault thus list `TIA_Reject` for the owner and each watchtower.

A watchtower that sees several unexpected releases rejects all of them in a single transaction.

REVIEW: ^^ refer to the token-standard-wallet-utils template that can be used for that. Don't require it, but add the pointer.

### Wallet and Watchtower Guidance

Wallets SHOULD show vaults separately from other pending transfers and from ordinary self-transfers, offer input forms for vault requests, and warn owners against release delays shorter than the time they need to detect a stolen key and rotate it.

Watchtowers SHOULD cancel all releases that the owner did not tell them to expect, and alert the owner about them.

^^ make guidance two staged: watchtower should alert owner, and may also implement automatic cancellation policies.

## Canton Coin Implementation

The Amulet registry implements vaults for CC as follows.

### New Network Configuration Parameters

The `AmuletConfig` gets an optional vault configuration with these parameters, which can be changed by SV voting:

* `vaultMaximumReleaseDelay`: default 30 days.
* `vaultMinimumAmount`: default 10,000 CC.

### Implementation Approach

The implementation reuses the building blocks of the [`GovernanceLock` implementation](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml) of CIP-0127:

* Vaults are a new template that is signed by the DSO party and the owner, and that holds a `LockedAmulet` locked for the DSO party.
  Like governance locks, it uses the contract key consisting of all vault parameters to find and merge vaults with the same key, merging at most 20 vaults per transaction.
* Releasing splits the `LockedAmulet` into a locked part and a part whose lock expires at the release time, analogous to how unlocking a governance lock creates a vesting lock.
* The Amulet `TransferFactory` handles self-transfers with a vault memo as vault requests.
  It already rejects ordinary transfers whose memo starts with a `cip-<number>/memo:` prefix, so vault requests cannot be confused with ordinary self-transfers.
* SV automation archives releasing vaults after their release time, analogous to the archival of fully vested governance locks.

# Rationale

We optimized the design for the following priorities:

1. Protect against theft via stolen signing keys, without adding a way for anybody else to take the funds.
2. Keep vault semantics simple for owners to reason about and for any registry to implement.
3. Allow any wallet that supports two-step transfers to use vaults from day one.
4. Minimize the delivery cost by reusing the implementation approach of governance locks.

## Relation to Bitcoin Vaults

REVIEW: do a bit more background research on how wallets in bitcoin and ethereum support vaults, and what the right BIPs and EIPs are to refer to here. The one below for example seems to be deprecated.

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

1. **Authority stored in contracts.** While holding the stolen key, the attacker can create contracts signed by the owner that let an attacker-controlled party act with the owner's authority later,
   e.g., long-lived transfer commands or delegations.
   Such contracts keep their authority after the key is rotated.
   If the owner lets a release complete while such a contract exists, the attacker can drain the released funds.
   Owners MUST cancel all releases requested during the compromise, and review and archive the contracts created with their authority before letting releases complete.
   Some contracts may not be archivable by the owner alone.
   In that case the funds should stay in the vault, which is possible because the owner can keep cancelling releases.
   A recovery to a fresh party would avoid this cleanup.

Note sure about this ^^. Only contracts vetted by the hosting validator nodes can be created. So only well-known delegations need to be reviewed.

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
* **Owner escape release:** the owner could request a release with the registry's maximum release delay that watchtowers cannot cancel.
  This would bound the griefing by malicious watchtowers, but it would also let an attacker with the owner key bypass the watchtowers.
  As watchtowers are optional and chosen by the owner, we prefer the simpler logic of letting watchtowers cancel every release.
* **Transfers to a special lock manager party:** the governance locks of CIP-0127 represent locks as transfers to an unhosted special party.
  Self-transfers avoid introducing such a party, and they let owners cancel releases with the reject choice of both `TransferInstructionV1` and `TransferInstructionV2`, as they are the receiver.
* **A dedicated action to cancel all releases of a vault:** this would protect watchtowers against an attacker that splits a vault into many partial releases.
  However it is difficult to implement under Daml's UTXO semantics, and it is no better than rejecting all the releasing vaults in a single transaction.
* **A separate request to cancel a release:** rejecting the transfer instruction that represents the releasing vault reuses an action that wallets already support.
* **A separate memo field for the release time:** reusing the transfer's `executeBefore` field avoids an extra field, and wallets already let users set it.

Question: is this field usage documented?

* **No minimum vault amount:** every vault consumes storage on the registry's nodes.
  A minimum amount prevents dust vaults without restricting legitimate use.

# Reference Implementation

To be provided in the [Splice repository](https://github.com/canton-network/splice).

# Copyright

This CIP is licensed under [CC0-1.0: Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

# Changelog

* Dec 8, 2026: Initial draft created.
