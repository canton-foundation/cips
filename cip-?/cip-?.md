## CIP - TBD Manage Super Validator Weights on Ledger

<pre>
  CIP: TBD
  Layer: Splice
  Title: Manage Super Validator Weights on Ledger
  Author:
    Arkadiusz Konior
    Daniel Oliveira
    Przemysław Pawelec
    Jose Velasco
  Discussions-To: https://lists.sync.global/g/cip-discuss/topic/121966699
  Status: Draft
  Type: Standards Track
  Created: 2026-09-30
  License: CC0-1.0

</pre>

## Abstract

Multiple Super Validator Rights Owners currently may host their weights on a single Super Validator Node, and one SV Rights Owner may have its weight split across several SV Nodes.
The weights of these SV Rights Owners are combined and represented on-ledger under the name of the SV Node Operator.

The management of SV Rights Owners, along with their weights and beneficiaries, happens off-ledger
via a configuration file managed by the Super Validator node operators in a public GitHub repository ([example approved-sv-id-values.yaml](https://github.com/canton-foundation/configs/blob/be39bf888e46ac030b0f205c69784289482b07d4/configs/MainNet/approved-sv-id-values.yaml)).
Not only does this not take advantage of the transparency and trust provided by the ledger, but the process of
applying changes is slow, cumbersome, and must happen serially.

This proposal moves management of SV Rights Owners, their weights and beneficiaries onto the ledger,
thereby removing friction from the management process and preparing the code for future changes that require the weights to be represented on-ledger (e.g., [automatic SV underlock enforcement from CIP-0127](https://github.com/canton-foundation/cips/blob/main/cip-0127/cip-0127.md#automatic-enforcement-of-sv-underlocking)).

## Specification

### 1. Objective
This CIP will align the Daml ledger model with current practices when it comes to the management of SV Rights Owners and their beneficiaries.

Super Validator weights are currently managed as follows:

- SV Nodes are represented on the ledger with a weight assigned to them.
- Each SV Node keeps an off-ledger configuration of its SV Rights Owners and their beneficiaries (including the weights).
- For coupon creation, each SV Node uses the beneficiaries mechanism present in the Daml model to create coupons
  for their SV Rights Owners and their beneficiaries, with weights derived from the off-ledger configuration.
- Adding or removing an SV Rights Owner involves the SV Node requesting a vote to change its own reward weight,
  followed by the SV Node Operator updating the node's off-ledger beneficiary configuration.
- All other SVs need to configure the node's total weight off-ledger, so that the off-ledger configuration can be used for re-onboarding,
  in case offboarding is required for any reason.
- Escrowed rewards are implemented using ghost parties in the off-ledger configuration.

Crucially, SV Rights Owners, escrowed weights and beneficiaries are not represented on the ledger.

This CIP introduces the following changes:

- A Daml ledger data model including `SvRightsOwner` and `SvRightsOwnerInfo`, which store an SV Rights Owner's reward weight on each of its SV Nodes (`SvNodeAssignment`).
- Elimination of the off-ledger weight configuration for the purpose of SV rewards.
- SV Rights Owner onboarding, offboarding, and weight updates via on-ledger governance votes.
- The weights of any SV Rights Owners can be updated independently and in parallel.
- An SV Rights Owner can be assigned to several SV Nodes, with at most one assignment per SV Node, and the reward coupons of an assignment can be issued only by its SV Node.
- Each SV Rights Owner is managed by a single party, and each of its SV Node assignments has its own beneficiaries.
- The SV Node Operator now will issue coupons to all recipients according to the on-ledger beneficiary configuration.
- SV Rights Owners will be able to manage their own beneficiaries without requiring approvals, actions by SV Node Operators, or votes from other SVs.
- Migration from the existing to the new model will replace the legacy SV coupon creation flow.
- Despite that, migration preserves continuity of SV rewards.
- Escrowed weights are tracked on-ledger, explicitly under the corresponding SV Rights Owner.

### 2. Implementation Mechanics
#### Introduction
With this CIP, an SV Rights Owner is represented on the ledger with one assignment per SV Node that creates its coupons.
Each assignment holds the reward weight on that SV Node, its escrowed weights and its beneficiaries.
In addition, we store the proportion of rewards each beneficiary should receive.
To change the reward weight of an SV Rights Owner, an SV vote is required.
SV Rights Owners can change their beneficiary configuration at will.

This replaces the weights and beneficiaries in the `approved-sv-id-values.yaml` off-ledger configuration.

If a node operator is itself an SV Rights Owner, it will also be represented as an SV Rights Owner with its own nodes assigned.
Its weight will be managed in the exact same way as all other SV Rights Owners.

After the migration to the new model, SV Nodes no longer have any weight associated with them directly.
The `SvInfo.svRewardWeight` field is deprecated. See the Backwards Compatibility section for more information.

#### SV Rights Owner Management
A dedicated UI will be built and provided as part of implementing this CIP, in a new dApp for SV Rights Owners, so that an SV Rights Owner administrator can:

- View information about its SV Rights Owner status
- See its SV Node assignments
- Manage its beneficiaries

This is tied to choices in the Daml model.
SV Rights Owners must use a wallet with [CIP-0103 support](https://github.com/canton-foundation/cips/blob/main/cip-0103/cip-0103.md) to use this new UI.

Both the existing SV UI and Scan UI include information about SV Rights Owners,
supported by an endpoint in the Scan API.

The following actions that require a vote are added to the Daml model and the SV UI to manage SV Rights Owners:

- Add (onboard) an SV Rights Owner
  - `DsoRules_AddSvRightsOwner`
- Update an SV Rights Owner's weights, escrowed weights, party or SV Node assignments
  - `DsoRules_UpdateSvRightsOwnerInfo`
- Remove (offboard) an SV Rights Owner
  - `DsoRules_RemoveSvRightsOwner`
- Migrate the network to on-ledger SV Rights Owners (once)
  - `DsoRules_MigrateToOnLedgerSvRightsOwners`

The SV Rights Owner's party can, without a vote, set the beneficiaries and default beneficiaries of its assignments (`DsoRules_UpdateSvRightsOwnerBeneficiaries`)
and move the SV Rights Owner to a new party, e.g. to rotate its keys (`DsoRules_UpdateSvRightsOwnerParty`).

#### Coupon Creation
SV Reward Coupons continue to be created by each SV Node, now for the SV Rights Owner assignments on that SV Node.
Each round, one `SvRewardCoupon` is created for each party that receives part of an assignment's weight:
its escrow beneficiaries, its beneficiaries and, for any leftover weight, its default beneficiary.
Escrow coupons are expected to expire unclaimed (see [Changes to Escrowed Rewards](#changes-to-escrowed-rewards)).

`DsoRules` is extended with a choice, `DsoRules_ReceiveSvRewardCouponV2`, to create these coupons.
A new `SvRightsOwnerRewardState` contract, one per assignment, tracks the reward collection state to ensure
no double-dipping happens.

For each assignment, the Daml model guarantees that its coupons are created at most once per round, with the correct weights.
Making sure that each such coupon actually gets created will _not_ be enforced by the Daml model.
The responsibility for the timely creation of the coupons of an assignment lies solely with its SV Node Operator.
In the case of an SV Node outage (or a malicious SV Node), no coupons are created for the assignments on that SV Node;
the SV Rights Owner's assignments on other SV Nodes are not affected.

No UI changes are expected regarding coupon creation.

#### Migration
A new choice, `DsoRules_MigrateToOnLedgerSvRightsOwners`, is provided to allow migration from the old model to the new.

This migration action will require a vote from SVs and will be made available in the SV UI.

The migration argument will specify the resulting SV Rights Owners.
There are several constraints for this operation,
most importantly the current weight of each SV Node must equal the total weight of the SV Rights Owner assignments created on that SV Node.
The migration will affect some technical on-ledger contracts, see [Backwards Compatibility section](#backwards-compatibility) for details.

Each organization that becomes an SV Rights Owner needs to choose the party that will manage its SV Rights Owner on-ledger.
A proposed mapping based on the `approved-sv-id-values.yaml` to SV Rights Owner model will be prepared and sent for review.
As of this CIP, this party is responsible only for managing beneficiaries and for moving the SV Rights Owner to a new party.

Other than a software update, the migration does not require action to preserve existing reward-minting operations.
Migration preserves continuity of SV rewards.

#### Changes to SV Node Onboarding Flow
As SV Nodes no longer have any weight associated with them, the SV Node onboarding flow will be changed to reflect this.
In the typical case of a new SV Node with some associated reward weight, the onboarding will be done in two steps:

1. The SV Node is onboarded (with no weight attached to it).
2. The SV Node Operator is also voted in as an SV Rights Owner.

The same two steps are required for complete offboarding.
Offboarding only the SV Node does not remove the SV Rights Owner assignments on it: they get no coupons until an SV Node is onboarded again under the same name, or a vote moves them to another SV Node or removes them.

#### Changes to Escrowed Rewards

The current escrowed rewards system, which uses a ghost-party setup configured off-ledger, will be replaced with explicit tracking of escrowed weights under each SV Rights Owner.
An SV Rights Owner can have multiple escrowed weights per SV Node assignment.
Each escrowed weight goes to an escrow beneficiary (today's ghost party), whose coupons, as today, are expected to expire into the unclaimed rewards pool.

All changes to escrowed weights, including milestones, fulfillment, etc., will require a voted change to SV Rights Owner structure.

#### Data Model

This graph presents the solution's Daml model, which contains relations between important entities:

```mermaid
classDiagram
    direction TB
    class DsoRules {
        <<template>>
        svs : Map Party SvInfo
        svRightsOwners : Optional #40;Set Text#41;
        DsoRules_UpdateSvRightsOwnerBeneficiaries(name, baseInfo, newInfo, rightsOwnerParty)
    }
    class SvRightsOwner {
        <<template>>
        dso : Party
        name : Text
        info : SvRightsOwnerInfo
    }
    class SvRightsOwnerKey {
        dso : Party
        name : Text
    }
    class SvRightsOwnerInfo {
        rightsOwnerParty : Party
        svNodeAssignments : TextMap SvNodeAssignment
    }
    class SvNodeAssignment {
        svNodeName : Text
        rewardWeight : Int
        escrowBeneficiaries : [EscrowBeneficiary]
        beneficiaries : [BeneficiaryInfo]
        defaultBeneficiary : Party
    }
    class EscrowBeneficiary {
        beneficiary : Party
        rewardWeight : Int
    }
    class BeneficiaryInfo {
        beneficiary : Party
        rewardRatio : Decimal
    }
    class SvRewardCoupon {
        <<template>>
        dso : Party
        sv : Party
        beneficiary : Party
        round : Round
        weight : Int
        svRightsOwnerName : Optional Text
    }
    class UnclaimedReward {
        <<template>>
        dso : Party
        amount : Decimal
    }
    class SvRightsOwnerRewardState {
        <<template>>
        dso : Party
        svRightsOwnerName : Text
        svNodeAssignmentId : Text
        state : RewardState
    }
    class SvRightsOwnerRewardStateKey {
        dso : Party
        svRightsOwnerName : Text
        svNodeAssignmentId : Text
    }
    DsoRules ..> SvRightsOwner : owner names
    SvRightsOwner -- SvRightsOwnerKey : key
    SvRightsOwner *-- SvRightsOwnerInfo
    SvRightsOwnerInfo *-- "1..n" SvNodeAssignment : keyed by a stable id, at most one per SV Node
    SvNodeAssignment *-- "0..20" EscrowBeneficiary : part of rewardWeight, set by vote
    SvNodeAssignment *-- "0..20" BeneficiaryInfo : share of rewardWeight minus escrow
    SvNodeAssignment ..> DsoRules : svNodeName is an SV in svs
    SvNodeAssignment ..> SvRightsOwnerRewardState : one per assignment, kept when it moves
    SvRightsOwnerRewardState -- SvRightsOwnerRewardStateKey : key
    SvNodeAssignment ..> SvRewardCoupon : each round, one per receiving party
    SvRewardCoupon ..> UnclaimedReward : escrow coupons expected to expire unclaimed
```

## Motivation

Keeping SV Rights Owner weights completely off-ledger has several problems:

- Onboarding, offboarding, or changing the weight of an SV Rights Owner is a laborious process. It requires a vote to change the SV Node's weight, followed by an off-ledger configuration change on that SV Node.
- Onboarding, offboarding, or changing the weight of an SV Rights Owner can only happen sequentially for each SV Node.
  We have to wait for a vote to conclude before requesting another SV Node weight change.
- Full trust in SV Nodes is required to manage their SV Rights Owners. Each SV Node can arbitrarily change the distribution of its reward allocation every round.
- SV Rights Owners have to depend on their SV Node to change its off-ledger configuration when managing beneficiaries.
- Further developments that rely on SV Rights Owner weight are currently hard to implement (e.g., weighted voting or [automatic SV underlock enforcement](https://github.com/canton-foundation/cips/blob/main/cip-0127/cip-0127.md#automatic-enforcement-of-sv-underlocking)).
- SV Rights Owners and their weights are not visible publicly in block explorers and in Scan APIs.
- Realizing escrowed rewards also requires off-ledger configuration.

This proposal solves all of these issues and provides a strong base for further developments involving SV weight and rewards.

## Rationale

This approach is broadly in line with existing conventions, reuses what exists as much as possible, and is almost fully backward compatible with an easy migration path.

The possibility of storing SV Rights Owner information in `DsoRules` itself, rather than having separate contracts, was considered.
This has the disadvantage of increasing contention for `DsoRules`, which might become significant if,
for example, further developments around automated weight updates become a reality.

An SV Rights Owner whose weight is split across several SV Nodes is represented by one contract with an assignment per SV Node.
This keeps the whole weight of an SV Rights Owner in one place, so a vote changes it atomically.

Having a bulk choice/vote to add/remove/update was also considered but decided against because
it makes votes harder to reason about and is less aligned with the existing conventions in Splice.

## Backwards compatibility

All provided software and operations will be fully backwards compatible before and after migration.
Third-party ledger observability tools might require an update to reflect changes in the underlying Daml code.

The implementation affects the existing system only after a migration is voted on and executed.

### Data model

The `SvInfo.svRewardWeight` field is deprecated. The migration sets it to 0 for every SV Node, in the same transaction that creates the SV Rights Owners, and it is required to be 0 afterward.
It is being replaced with `SvNodeAssignment.rewardWeight`, which will be part of `SvRightsOwnerInfo`.
Multiple weights can exist for a single Rights Owner, one per node assignment.

The choice `DsoRules_UpdateSvRewardWeight` is replaced by `DsoRules_UpdateSvRightsOwnerInfo`.
After the migration, the old choice will be refused.

In addition, the `svRewardWeight` parameter is deprecated in the following choices:
- `DsoRules_AddSv`
- `DsoRules_ConfirmSvOnboarding`

This parameter will be required to be 0. An error message will instruct to set reward weights using new choices.

As a consequence, references in CIP-0111 to `Update Sv Reward Weight` should be understood as updates to `SvRightsOwnerInfo` after the migration defined in this proposal is complete.

Moreover, the existing SV onboarding flow will be affected by migration. Any onboarding with a nonzero `SvInfo.svRewardWeight` will be rejected.

### Rewards
The introduction of `SvRightsOwner` preserves the existing reward system. However, the Daml reward-creation choice is changing:
`DsoRules_ReceiveSvRewardCoupon` is replaced by `DsoRules_ReceiveSvRewardCouponV2`.
For SV Node Operators, up-to-date software will be required after migration to continue creating coupons.

#### SV Reward State

`SvRewardState` will be replaced by a new state tracking contract `SvRightsOwnerRewardState`.
Each SV Rights Owner will have one reward state for each of its SV Node assignments.
Their use in the reward process remains otherwise unchanged.
The migration copies the reward state of each SV Node to every assignment on that SV Node, so no round is skipped or rewarded twice.

## Reference implementation

The implementation can be tracked in the Splice feature fork: https://github.com/canton-network/splice-on-ledger-sv-weights
The Daml part, with its tests, is in https://github.com/canton-network/splice-on-ledger-sv-weights/pull/91

## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## Changelog

* 2026-09-30: Initial draft.
* 2026-10-02: Clarified SV Node operator's role in the minting process.
* 2026-10-05: Editorial changes. Added Changes to Escrowed Rewards section.
* 2026-10-06: Wording corrections and clarifications.
* 2026-10-19: Additional editorial changes.
* 2026-10-20: Reward during migration section is now more precise.
* 2026-10-26: Mentioned dApp as a chosen way to deliver beneficiaries management.
* 2026-10-29: Additional external links. Backwards compatibility section is now more precise about obsoleting `SvInfo.svRewardWeight`.
* 2026-11-20: Added new design for escrowed rewards.
* 2026-11-25: No more reward loss possible. Entity graph.
* 2026-12-03: Aligned with the reference implementation: SV Node assignments, escrow beneficiaries, package vetting, shorter Backwards compatibility section.
