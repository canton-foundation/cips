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

This CIP adds *time-locked vaults* to the [CIP-0056](../cip-0056/cip-0056.md) Canton Network Token Standard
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

The design reuses the patterns established for governance locks by [CIP-0127](../cip-0127/cip-0127.md) and their implementation in [Splice](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml):
locks backed by locked holdings, configurable controllers given as sets of sets of parties, identifying locks by value with automatic merging, minimum lock amounts, and a compatibility mode that lets any wallet that supports two-step transfers use vaults.

# Specification

The specification has three parts.
The [high-level specification](#high-level-specification) defines the functionality of vaults and is aimed at asset owners, wallet providers, and registry operators.
The [token standard extension](#token-standard-extension) specifies the Daml interfaces and off-ledger APIs that registries implement.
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
* **Vault manager party**: the special party `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`. It is used in the [compatibility mode](#compatibility-mode) to address vault operations and to display vaults in wallets.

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

##### Controllers on Vault Actions

By default, the owner controls both requesting and cancelling a release.

As for [CIP-0127 locks](../cip-0127/cip-0127.md#controllers-on-lock-actions),
the owner can give custom controllers for each action when creating the vault.
They are given as a non-empty set of non-empty sets of parties.
The action happens once all parties in any one of these sets authorize it.
All controllers are observers of the vault, so that they can monitor it.

##### Authorization in Separate Steps

As in the CIP-0127 implementation, controllers can authorize an action jointly in a single transaction,
or one after the other, each in their own transaction:

1. A controller *proposes* the action. This creates a *vault proposal* that records the proposer's approval.
2. The other controllers *accept* or *reject* the proposal.
   Vault proposals are displayed in wallets as pending transfer instructions,
   and controllers vote using the accept and reject choices of `TransferInstructionV2`.
   The proposers can withdraw the proposal.
3. The proposal is executed as soon as all parties of one controller set have accepted it.
   It is rejected once all proposers have rejected it, or once every controller set contains a party that rejected it.

Vault proposals expire, so that pending proposals do not accumulate.
Release proposals expire after the registry's maximum time-to-live for transfer instructions,
or at their release delay start time if that is earlier.
Cancel proposals expire at the release time of the releasing vault they target.

A proposal whose actors already form a full controller set executes immediately.
Thus vaults with default controllers never create proposals.

The two kinds of controllers serve different purposes:

* **Release controllers** decide who can start moving funds out of the vault.
  Requiring several parties to authorize a release (e.g., `{owner, co-signer}`) means an attacker has to steal more keys before the delay even starts.
* **Cancel controllers** decide who can stop a release.
  Adding a watchtower (e.g., `{owner} | {watchtower}`) allows a third party to cancel suspicious releases without holding any authority over the funds.

Neither kind of controller can send the funds anywhere other than to the vault owner.
Controllers are never trusted with the *safety* of the funds.
Their power over the *liveness* of releases is bounded by the [owner escape release](#owner-escape-release):
no party other than the owner can keep the funds locked for longer than the registry's maximum release delay.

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

##### Automatic Vault Merging

Vaults are identified by their *vault key*.
The key consists of the registry admin, the owner, the instrument, the release delay, the release and cancel controllers, and the vault state (locked, or releasing with its release time).
When a new vault is created with the same key as an existing locked vault, the registry SHOULD merge its amount into the existing vault.
This can be used to top up a vault.

As for [CIP-0127](../cip-0127/cip-0127.md#automatic-lock-merging), merging is best effort.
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
  This matches the unlock of CIP-0127 locks with custom controllers in the reference implementation.
* the *effective release delay* is the minimum of the vault's release delay and the registry's current maximum release delay.
  Thus, if the registry lowers its maximum, then the lower maximum also applies to existing vaults.

For a partial release, both the remaining locked vault and the releasing vault MUST hold at least the minimum vault amount.

#### Owner Escape Release

Custom release controllers can refuse to release, and custom cancel controllers can cancel every release.
To guarantee that funds are never locked for longer than the registry allows,
the owner can always request an *escape release* on their own, independently of the release controllers:

* Its release delay is the registry's current maximum release delay, irrespective of the vault's release delay.
* It can only be cancelled by those sets of cancel controllers that include the owner.
  If no such set exists, it cannot be cancelled.

The escape release does not weaken the protection against a stolen owner key:
the attacker still has to wait for the maximum release delay, and the owner can cancel the release (if they are a cancel controller) and rotate the key in the meantime.
It does however allow an attacker with the owner key to bypass a co-signer in the release controllers, at the cost of the longer delay.
Owners who want a co-signer to be required for every release SHOULD choose a cancel controller set that contains only the owner and the co-signer.

Releasing vaults record whether they result from an escape release.

#### Release

At the release time, the funds of a releasing vault become available to the owner without further action.
Registries implement this by locking the holdings of a releasing vault with a lock that expires at the release time
(`Lock.expiresAt` in [`HoldingV1`](https://github.com/canton-network/splice/blob/main/token-standard/splice-api-token-holding-v1/daml/Splice/Api/Token/HoldingV1.daml) and [`HoldingV2`](https://github.com/canton-network/splice/blob/main/token-standard/splice-api-token-holding-v2/daml/Splice/Api/Token/HoldingV2.daml)).
The owner can then use them like any holding with an expired lock, as already required of wallets by [CIP-0127](../cip-0127/cip-0127.md#holding-display-and-selection).
This is the same technique as for vesting locks in the CIP-0127 implementation.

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

As for the [CIP-0127 minimum lock amount](../cip-0127/cip-0127.md#minimum-lock-amount),
the minimum vault amount is enforced when creating a vault and on both resulting vaults of a partial release.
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

Registries publish their bounds via the [off-ledger API](#off-ledger-api), and enforce them on-ledger.

### Compatibility Mode

Owners and controllers whose wallets do not have a full integration can manage vaults using two-step transfers,
as supported by any wallet that implements the token standard's transfer instructions
(`TransferInstructionV1` or `TransferInstructionV2`).
The encoding follows the [CIP-0127 compatibility mode](../cip-0127/cip-0127.md#compatibility-mode).
Registries SHOULD support the compatibility mode.

Metadata keys are prefixed with `cip-XXXX/`.
Memos start with `cip-XXXX/memo:`, followed by `key=value` pairs separated by `&`.
The memo lists the same key-value pairs as the metadata, without the prefix.
Durations and times are given in microseconds (since the Unix epoch for times), so that wallets can copy them from displayed vaults into requests and they round-trip exactly.
Custom controllers are encoded as JSON lists of lists of party ids, e.g. `[["A"],["W"]]`, as for CIP-0127 locks in the reference implementation.
The keys `vault-release-controllers` and `vault-cancel-controllers` are omitted for default controllers.

#### Vault Display in Wallets

Vaults are displayed as pending transfers with:

* sender: `<owner>`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: the vault amount
* memo tag: `cip-XXXX/memo:<vault-parameters>`

Locked vaults have the key-value pairs:

* `vault-status=locked`
* `vault-release-delay-micros=<release delay in microseconds>`
* `vault-release-controllers=<controllers>` (only for custom release controllers)
* `vault-cancel-controllers=<controllers>` (only for custom cancel controllers)
* `vault-release-delay-info="release takes <decimal> days"`

Releasing vaults have the key-value pairs:

* `vault-status=releasing`
* `vault-release-delay-micros=<release delay in microseconds>`
* `vault-release-controllers=<controllers>` (only for custom release controllers)
* `vault-cancel-controllers=<controllers>` (only for custom cancel controllers)
* `vault-release-time-micros=<release time in microseconds since the Unix epoch>`
* `vault-escape-release=true` (only for escape releases)
* `vault-release-info="releasing at <release time in ISO 8601>"`

Vault proposals are displayed as pending transfers from the proposer to the vault owner,
with a memo that gives the request as `request=accept-to-<request>` (e.g., `request=accept-to-request-release`)
followed by the request's parameters and the key-value pairs of the targeted vault.

Wallets that implement `TransferInstructionV2` also see the available actions:
`TIA_Custom "cip-XXXX/request-release"` with the release controllers on locked vaults,
and `TIA_Custom "cip-XXXX/cancel-release"` with the cancel controllers on releasing vaults.

*Example:* A locked vault of 2M CC with a release delay of 72 hours is displayed as:

* sender: `A`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 2M CC
* memo: `cip-XXXX/memo:vault-status=locked&vault-release-delay-micros=259200000000&vault-release-delay-info="release takes 3.0 days"`

#### Vault Actions

Vault actions are requested by creating a transfer to the vault manager party with a memo tag that gives the request and its parameters.
Requests that do not lock new funds ignore the transfer amount and return any input holdings unchanged.
Wallets SHOULD allow the amount `0.0` for them and not select input holdings in that case.

Release and cancel requests identify the targeted vault by its key.
Its owner is given by `target-vault-owner=<owner>`, which MAY be omitted when the sender is the owner.
Requests on vaults with custom controllers MUST include the `vault-release-controllers` and `vault-cancel-controllers` of the targeted vault,
and they MAY be sent by any controller of the requested action.
They create a vault proposal if the sender alone does not form a full controller set.

##### Creating a Vault

* sender: `<owner>`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: `<amount-to-lock>`
* memo tag: `cip-XXXX/memo:`
  * `request=create-vault&`
  * `vault-release-delay-micros=<release delay in microseconds>`
  * optionally `&vault-release-controllers=<controllers>`
  * optionally `&vault-cancel-controllers=<controllers>`

*Example:* `A` creates a 2M CC vault with a release delay of 72 hours using this transfer:

* sender: `A`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 2M CC
* memo tag: `cip-XXXX/memo:request=create-vault&vault-release-delay-micros=259200000000`

With watchtower `W` as an additional cancel controller, the memo tag would be:

* `cip-XXXX/memo:request=create-vault&vault-release-delay-micros=259200000000&vault-cancel-controllers=[["A"],["W"]]`

##### Requesting a Release

* sender: `<release controller>`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: `<ignored>`
* memo tag: `cip-XXXX/memo:`
  * `request=request-release&`
  * `release-amount=<amount-to-release>&`
  * `release-delay-start-time=<start time in ISO 8601 format>&`
  * `vault-status=locked&`
  * `vault-release-delay-micros=<release delay in microseconds>`

The release delay start time MUST obey the bounds given in [Requesting a Release](#requesting-a-release).
For vaults with default controllers, the vault to release from is identified by its release delay.

The owner requests an [escape release](#owner-escape-release) by sending the same transfer with `request=request-escape-release` instead.
Its release delay start time MUST be at most 24 hours in the future.

*Example:* `A` requests the release of 500k CC from the vault created above, starting the delay at `2030-01-01T00:00:00Z`:

* sender: `A`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 0.0 CC
* memo tag: `cip-XXXX/memo:request=request-release&release-amount=500000&release-delay-start-time=2030-01-01T00:00:00Z&vault-status=locked&vault-release-delay-micros=259200000000`

The result is a releasing vault that is displayed as:

* sender: `A`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 500k CC
* memo tag: `cip-XXXX/memo:vault-status=releasing&vault-release-delay-micros=259200000000&vault-release-time-micros=1893715200000000&vault-release-info="releasing at 2030-01-04T00:00:00Z"`

##### Cancelling a Release

* sender: `<cancel controller>`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: `<ignored>`
* memo tag: `cip-XXXX/memo:`
  * `request=cancel-release&`
  * `vault-status=releasing&`
  * `vault-release-delay-micros=<release delay in microseconds>&`
  * `vault-release-time-micros=<release time in microseconds since the Unix epoch>`

The values that identify the releasing vault can be copied from the memo of the releasing vault.
Escape releases are identified by additionally including `vault-escape-release=true`.

To cancel all releases of a vault, send the same transfer with `request=cancel-all-releases` and without the `vault-release-time-micros` and `vault-escape-release` keys.

*Example:* `A` cancels the release from the previous example:

* sender: `A`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 0.0 CC
* memo tag: `cip-XXXX/memo:request=cancel-release&vault-status=releasing&vault-release-delay-micros=259200000000&vault-release-time-micros=1893715200000000`

The 500k CC are merged back into the locked vault of `A` with a release delay of 72 hours, which again holds 2M CC.

*Example:* Assume `A`'s vault has cancel controllers `[["A"],["W"]]`, and an attacker requested a release with release time `1893715200000000`.
The watchtower `W` cancels it with this transfer:

* sender: `W`
* receiver: `cip-XXXX_vault-manager::1220000000000000000000000000000000000000000000000000000000000000abcd`
* amount: 0.0 CC
* memo tag: `cip-XXXX/memo:request=cancel-release&target-vault-owner=A&vault-status=releasing&vault-release-delay-micros=259200000000&vault-cancel-controllers=[["A"],["W"]]&vault-release-time-micros=1893715200000000`

`W` alone forms a cancel controller set, so the cancellation executes immediately.

#### Limitations

The compatibility mode has these limitations:

1. Voting on vault proposals requires a wallet that supports accepting and rejecting `TransferInstructionV2` instructions.
   Wallets that only support `TransferInstructionV1` can create vaults and proposals, but cannot vote on them.
2. Custom controllers must be typed into the memo, which is error-prone without dedicated wallet support.
3. Vaults are shown as long-lived pending transfers in the wallet.

## Token Standard Extension

This section specifies the Daml interfaces and off-ledger API that registries implement to support a full integration of vaults with wallets, watchtowers, and other apps.
They follow the conventions of [CIP-0056](../cip-0056/cip-0056.md), and use the account and instrument types of Token Standard V2.

### Daml Interfaces

The interfaces are defined in a new Daml package `splice-api-token-vault-v1`.
The following sketch shows their structure; the final definitions will be part of the reference implementation.

```haskell
module Splice.Api.Token.VaultV1 where

-- | The parameters of a vault, which cannot change over its lifetime.
data VaultSpecification = VaultSpecification with
    admin : Party
      -- ^ The registry admin.
    owner : Party
      -- ^ The owner of the vaulted funds.
    instrumentId : InstrumentId
    releaseDelay : RelTime
      -- ^ How long it takes from a release request until the funds are released.
      -- MUST be positive and at most the registry's maximum release delay at creation.
    releaseControllers : Optional [[Party]]
      -- ^ Set of sets of parties that can request a release. `None` means `[[owner]]`.
      -- MUST NOT be empty or contain an empty set.
    cancelControllers : Optional [[Party]]
      -- ^ Set of sets of parties that can cancel a release. `None` means `[[owner]]`.
      -- MUST NOT be empty or contain an empty set.
  deriving (Eq, Show)

data VaultState
  = VS_Locked
  | VS_Releasing with
      releaseTime : Time
        -- ^ Time at which the funds are released, unless the release is cancelled first.
      isEscapeRelease : Bool
        -- ^ Whether this is an owner escape release, which only cancel controller sets
        -- that include the owner can cancel.
  deriving (Eq, Show)

data VaultView = VaultView with
    specification : VaultSpecification
    state : VaultState
    amount : Decimal
    lockedHoldingCids : [ContractId Holding]
      -- ^ Holdings locked by the registry to back the vault.
    originalVaultCid : Optional (ContractId Vault)
      -- ^ For correlating a vault across its updates, as for transfer instructions.
    meta : Metadata

interface Vault where
  viewtype VaultView

  nonconsuming choice Vault_RequestRelease : VaultActionResult
    -- ^ Request the release of funds from a locked vault.
    with
      actors : [Party]
        -- ^ MUST be a subset of one of the sets of release controllers.
        -- The release executes immediately if they form a full set,
        -- and creates a vault proposal otherwise.
      amount : Optional Decimal
        -- ^ `None` releases the whole vault.
      releaseDelayStartTime : Time
        -- ^ MUST be in the future, and at most 24 hours (default controllers)
        -- or 90 days (custom controllers) in the future.
      extraArgs : ExtraArgs
    controller actors
    do ...

  nonconsuming choice Vault_RequestEscapeRelease : VaultActionResult
    -- ^ Request an escape release, using the registry's maximum release delay.
    -- Always executes immediately.
    with
      amount : Optional Decimal
      releaseDelayStartTime : Time
        -- ^ MUST be in the future, and at most 24 hours in the future.
      extraArgs : ExtraArgs
    controller (view this).specification.owner
    do ...

  nonconsuming choice Vault_CancelRelease : VaultActionResult
    -- ^ Cancel the release of a releasing vault before its release time.
    with
      actors : [Party]
        -- ^ MUST be a subset of one of the sets of cancel controllers.
        -- The cancellation executes immediately if they form a full set,
        -- and creates a vault proposal otherwise.
      extraArgs : ExtraArgs
    controller actors
    do ...

data VaultActionResult = VaultActionResult with
    output : VaultActionOutput
    meta : Metadata

data VaultActionOutput
  = VAO_Completed with
      lockedVaultCid : Optional (ContractId Vault)
        -- ^ The locked vault resulting from the action, if any.
      releasingVaultCid : Optional (ContractId Vault)
        -- ^ The releasing vault resulting from the action, if any.
  | VAO_Proposed with
      proposalCid : ContractId TransferInstruction
        -- ^ The vault proposal that the remaining controllers vote on
        -- using the `TransferInstructionV2` accept and reject choices.

interface VaultFactory where
  viewtype VaultFactoryView

  nonconsuming choice VaultFactory_CreateVault : VaultFactory_CreateVaultResult
    -- ^ Lock funds in a new vault, or merge them into an existing one with the same key.
    with
      expectedAdmin : Party
      specification : VaultSpecification
      amount : Decimal
        -- ^ MUST be at least the minimum vault amount, unless it is `0.0`.
      inputHoldingCids : [ContractId Holding]
      requestedAt : Time
      extraArgs : ExtraArgs
    controller specification.owner
    do ...

  nonconsuming choice VaultFactory_CancelAllReleases : VaultActionResult
    -- ^ Cancel all releasing vaults with the given specification, up to a registry-defined limit.
    with
      actors : [Party]
        -- ^ MUST be a subset of one of the sets of cancel controllers.
      specification : VaultSpecification
      extraArgs : ExtraArgs
    controller actors
    do ...

  nonconsuming choice VaultFactory_GetParameters : VaultParameters
    -- ^ Fetch the current registry bounds for an instrument.
    with
      actors : [Party]
      instrumentId : InstrumentId
      extraArgs : ExtraArgs
    controller actors
    do ...

data VaultFactory_CreateVaultResult = VaultFactory_CreateVaultResult with
    vaultCid : ContractId Vault
    senderChangeCids : [ContractId Holding]
    meta : Metadata

data VaultParameters = VaultParameters with
    maximumReleaseDelay : RelTime
    minimumVaultAmount : Decimal
    meta : Metadata
```

Registries MUST implement the following:

1. Vault holdings are locked with `holders = [admin]`, and with `expiresAt = None` for locked vaults and `expiresAt = Some releaseTime` for releasing vaults.
2. The funds of a vault can only be paid out to its owner.
3. All parties in the release and cancel controllers are observers of the vault.
4. Vault contracts also implement `TransferInstructionV1` and `TransferInstructionV2` as specified in the [compatibility mode](#vault-display-in-wallets), so that wallets without a full integration display them.
   Their accept, reject, and withdraw choices fail.

5. Vault proposals implement `TransferInstructionV2` (and `TransferInstructionV1` for display),
   with the accept, reject, and withdraw choices implementing the voting specified in [Authorization in Separate Steps](#authorization-in-separate-steps).
   Their `availableActions` list the controller sets that can still accept or reject.

Reusing `TransferInstructionV2` for voting means that wallets need no new interface to take part in the authorization of vault actions.

### Off-Ledger API

Registries extend their off-ledger API with these endpoints, analogous to those of `transfer-instruction-v2`:

* `POST /registry/vault/v1/vault-factory`: returns the vault factory and the choice context for creating a vault or cancelling all releases.
* `POST /registry/vault/v1/{vaultId}/choice-contexts/request-release`: returns the choice context for `Vault_RequestRelease` and `Vault_RequestEscapeRelease`.
* `POST /registry/vault/v1/{vaultId}/choice-contexts/cancel-release`: returns the choice context for `Vault_CancelRelease`.
* `GET /registry/vault/v1/parameters/{instrumentId}`: returns the current maximum release delay and minimum vault amount for the instrument.

Registries that support vaults list `splice-api-token-vault-v1` in the `supportedApis` of their instruments in the [metadata API](https://github.com/canton-network/splice/blob/main/token-standard/splice-api-token-metadata-v1/openapi/token-metadata-v1.yaml).

### Wallet and Watchtower Integration

Wallets with a full integration SHOULD:

* show vaults separately from other locked holdings, including their release delay and, for releasing vaults, their release time;
* let owners choose release and cancel controllers when creating a vault;
* warn owners before they choose a release delay that is shorter than the time they need to detect a stolen key and rotate it.

Watchtowers SHOULD subscribe to the creation of releasing vaults and vault proposals whose cancel controllers include them,
compare them against the releases the owner told them to expect, and cancel any other releases.
Watchtowers SHOULD use "cancel all releases" when they see several unexpected releases of the same vault.

## Canton Coin Implementation

The Amulet registry implements vaults for CC as follows.

### New Network Configuration Parameters

The `AmuletConfig` gets an optional vault configuration with these parameters, which can be changed by SV voting:

* `vaultMaximumReleaseDelay`: default 30 days.
* `vaultMinimumAmount`: default 10,000 CC, which matches the CIP-0127 minimum lock amount.

Vaults can be created once SVs have voted to set the vault configuration.

### Implementation Approach

The implementation reuses the building blocks of the [`GovernanceLock` implementation](https://github.com/canton-network/splice/tree/main/daml/splice-amulet/daml/Splice/GovernanceLock.daml),
including the support for custom controllers built on the [`locking/m2` branch](https://github.com/canton-network/splice-sv-fa-locking/tree/locking/m2):

* Vaults are a new template that is signed by the DSO party and the owner, and that holds a `LockedAmulet` locked for the DSO party.
  Like governance locks, it uses the contract key consisting of all vault parameters to find and merge vaults with the same key, merging at most 20 vaults per transaction.
* Releasing splits the `LockedAmulet` into a locked part and a part whose lock expires at the release time, analogous to how unlocking a governance lock creates a vesting lock.
* Custom controllers reuse `Splice.GovernanceLock.Controllers`, and vault proposals reuse the generic proposal and voting flow of `Splice.GovernanceLock.Proposal`.
* The memo encoding and parsing reuse `Splice.Util.Memo`.
* The Amulet `TransferFactory` handles transfers to the vault manager party, in the same way it handles transfers to the CIP-0127 lock manager party.
* SV automation archives releasing vaults after their release time, analogous to the archival of fully vested governance locks.

As for governance locks, all locking and unlocking happens through zero-fee transfers.

## Delivery Plan

We propose to deliver vaults in the following increments:

1. **Daml interfaces and off-ledger API:** publish `splice-api-token-vault-v1` and the OpenAPI specification, so that registries and wallets can start integrating.
2. **CC vaults in compatibility mode:** support CC vaults with default and custom controllers via two-step transfers, including the configuration parameters and SV automation.
   This builds on the custom controller support for governance locks, and can be delivered once that has landed.
3. **CC vaults via the Daml interfaces:** implement `splice-api-token-vault-v1` for CC vaults.
4. **Wallet and watchtower integrations:** led by wallet providers and watchtower operators.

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
4. Reuse the patterns, and much of the code, of CIP-0127 governance locks.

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
A recovery party can be added in a backwards-compatible way, as an optional field of the vault specification, should a concrete need arise.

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

* **Recovery party fixed at vault creation:** a direct copy of the Bitcoin design.
  The cancel controllers could sweep a vault into a locked "pending recovery" contract that a recovery party accepts later.
  This additionally covers compromised namespace keys and hosting participants, and avoids the cleanup of authority stored in contracts.
  However it requires owners to manage a second party, adds a third vault state and its own off-ledger API, and complicates the compatibility mode.
  See [Relation to Bitcoin Vaults](#relation-to-bitcoin-vaults) for why we consider cancel plus key rotation sufficient.
* **Linear vesting over the release delay:** CIP-0127 vesting locks release funds linearly.
  For vaults this would allow an attacker to take part of the funds before the owner reacts, and it requires a pull-based withdrawal step.
  Releasing all funds at the end of the delay is simpler and better aligned with the purpose of vaults.
* **Mutable vault parameters:** letting owners change the release delay or controllers in place would require a delay for every change that weakens the protection.
  Releasing and creating a new vault achieves the same effect with the existing mechanisms.
* **Transfers and substitutions of vaults:** these are central to CIP-0127, because governance locks back an obligation of the lock subject.
  Vaults have no subject; transferring vaulted funds is a release followed by a transfer.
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
* **No minimum vault amount:** as for CIP-0127, every vault consumes storage on the registry's nodes.
  A minimum amount prevents dust vaults without restricting legitimate use.

# Reference Implementation

To be provided as part of the [Delivery Plan](#delivery-plan) in the [Splice repository](https://github.com/canton-network/splice).

# Copyright

This CIP is licensed under [CC0-1.0: Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

# Changelog

* Dec 8, 2026: Initial draft created.
