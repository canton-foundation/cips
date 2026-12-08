<pre>
  CIP: ?
  Title: Lower the Free Traffic Rate
  Author: Simon Meier, Bernhard Elsner
  Discussions-To: TODO
  Status: Draft
  Type: Tokenomics
  Created: 2026-11-10
  License: CC0-1.0
</pre>

# Lower the Free Traffic Rate

## Abstract

At the time of writing, every validator receives free base-rate traffic:
a 200 KB burst that refills every 20 minutes.
At a traffic price of 60 $/MB, this is up to 14.4 MB, or $864, of free traffic per day per validator;
i.e., up to $0.7M per day across a network of 800 active validators.
This free traffic is a problem because it represents lost burn for the network and
allows earning app rewards without incurring any traffic costs.

The original purposes of this free traffic were to provide traffic for validator onboarding and basic operations, and
to cover the cost of protocol-mandated traffic (ACS commitments, confirmation responses, and time proofs).
This CIP proposes to lower the free traffic rate to a 100 KB [burst](#free-traffic-mechanics) that refills every 18 days, i.e., $10 of free traffic per month per validator,
and to serve these purposes through alternative mechanisms:

1. On MainNet, validator onboarding traffic can already be [purchased in Canton Coin (CC) using token standard wallets](https://docs.canton.network/global-synchronizer/deployment/synchronizer-traffic#buying-traffic-with-a-token-standard-transfer).
2. Protocol-mandated traffic is made free, but rate-limited to prevent abuse.
3. The lower free traffic rate pays for a validator's [background traffic](#sizing-the-free-traffic-rate), i.e., the traffic it needs to stay operational and to upgrade Splice.
4. On TestNet, the Canton Foundation offers a traffic faucet for validator operators.
5. On DevNet, the free traffic rate stays as it is, so that the automated tests that spin up new validator nodes keep working as-is.

## Motivation

The current free traffic rate is misaligned with the tokenomics in three ways:

- **Farming incentive.**
  Transactions on free traffic cost the submitter nothing, but can still earn app rewards.
  Any such transaction whose only purpose is to earn rewards converts free traffic into minted CC.
  This dilutes the rewards of apps with real utility,
  contrary to the goal of app rewards: to incentivize useful activity.
  Lowering the free traffic rate to what a validator's background traffic needs bounds this incentive to about $10 per month per validator,
  without having to distinguish farming from real usage.
- **Unpriced resource usage.**
  Free traffic consumes sequencer capacity but burns no CC:
  up to \$0.7M per day at full usage at a price of 60 \$/MB.
  For comparison:
  each validator's free traffic of 14.4 MB per day is about 180 times the 80 KB per day that its hourly status reports consume
  (see [Traffic Costs of Validator Operations](#traffic-costs-of-validator-operations)).
- **Sybil incentive.**
  Every validator gets the same free traffic rate,
  so running additional validators just to collect it pays off.

Meanwhile, its original purposes are better served by other mechanisms:
bootstrapping new validators is [already solved on MainNet](#bootstrapping-problem-solved-on-mainnet),
protocol-mandated traffic can be made [free and rate-limited](#canton-protocol-changes),
and background traffic can be paid for by a [much lower free traffic rate](#free-traffic-rate-for-background-traffic).

## Specification

### Canton Protocol Changes

Make all protocol-mandated traffic free, but rate-limited to prevent abuse.
Confirmation responses have already been made free and rate-limited
in [CIP-0104](../cip-0104/cip-0104.md#free-protocol-conformant-confirmation-responses).
We propose to use the same approach for ACS commitments and time proofs; i.e., make them free and rate-limited.

The SV operators set the rate limits via the synchronizer parameters.
They choose them such that validators do not hit them during normal operation;
only misbehaving nodes would.

For example, the rate limit for ACS commitments can be set such that each validator can send one ACS commitment to every other validator per interval, which covers normal operation of even the most well-connected validators.
Likewise we expect the rate limit for time proofs to be calibrated to current network conditions so that normal operation is not hindered while preventing abuse.

### Lower Free Traffic Rate for Background Traffic on MainNet and TestNet

Lower the free base-rate traffic from a 200 KB burst that refills every 20 minutes to a 100 KB burst that refills every 18 days
(see the [Rollout Plan](#rollout-plan) for the exact parameters).
This amounts to about 5.6 KB per day, or about 167 KB ($10.00) per 30 days, of free traffic per validator,
which is meant to pay for the validator's background traffic
(see [Sizing the Free Traffic Rate](#sizing-the-free-traffic-rate)).


#### Traffic Faucet on TestNet

The Foundation offers a traffic faucet on TestNet:
a UI where validator operators request traffic purchases for their validators.
Using this faucet mirrors the use of a token standard wallet on MainNet.
The Foundation pays for these purchases with TestNet CC, typically from its own SV rewards.

The faucet is provided because acquiring TestNet CC can be more difficult than getting access to real CC.

#### No Change on DevNet

The free traffic rate on DevNet stays as it is to avoid disrupting existing automated tests that rely on it.

### Daily Validator Status Reports

Change validator nodes so that they send their [status reports](#validator-status-reports) daily instead of hourly.

### Rollout Plan

The rollout applies to MainNet and TestNet; DevNet is unchanged.

1. **After CIP acceptance:**
   the Foundation arranges for a [traffic faucet](#traffic-faucet-on-testnet) to be built, and offers it on TestNet.
2. **On TestNet, once the logical synchronizer upgrade (LSU) to PV38 has completed
   and the traffic faucet is available:**
   the SVs use the "*Set Amulet Rules Configuration*" vote proposal form,
   with an effective date 7 days after the proposal, to set:
   - `decentralizedSynchronizer.fees.baseRateTrafficLimits.burstAmount` from `200000` (200 KB) to `100000` (100 KB)
   - `decentralizedSynchronizer.fees.baseRateTrafficLimits.burstWindow.microseconds` from `1200000000` (20 min) to `1555200000000` (18 days)
3. **On MainNet, once the logical synchronizer upgrade (LSU) to PV38 has completed:**
   the SVs use the "*Set Amulet Rules Configuration*" vote proposal form,
   with an effective date 7 days after the proposal, to set:
   - `decentralizedSynchronizer.fees.baseRateTrafficLimits.burstAmount` from `200000` (200 KB) to `100000` (100 KB)
   - `decentralizedSynchronizer.fees.baseRateTrafficLimits.burstWindow.microseconds` from `1200000000` (20 min) to `1555200000000` (18 days)


## Rationale

### Background

#### Free Traffic Mechanics

Every synchronizer member has a balance of free base-rate traffic, which it uses before any purchased traffic.
This balance refills at a constant rate, such that an empty balance is full again after the *burst window*.
It never exceeds the *burst amount*, and a new member starts with a full balance.
The burst amount thus bounds how much free traffic a member can use at once,
and the burst amount divided by the burst window is the free traffic rate.

#### Traffic Costs of Validator Operations

The tables below list the traffic cost of the messages and transactions affected by this CIP.
Traffic costs are given in KB, where 1 KB = 1,000 bytes.
The \$-costs are computed at the traffic price of 60 \$/MB used throughout this CIP.
They are gross costs that do not take into account potential validator and app rewards.

The costs were measured on a local Splice test network in the Splice integration tests,
using the same `readVsWriteScalingFactor` of 4 as the production networks.
The costs of Daml transactions were read from the traffic summaries reported by Scan;
the costs of Canton protocol messages and topology transactions were read from the participants' logs.
The actual costs vary with the size of the payload and the number of recipients,
so the numbers below should be read as indicative.
Where measurements of the same transaction differed between test setups, the tables list the largest measured cost.

> **Note:** The test network runs a single SV node, whereas MainNet currently has 13.
> Transactions involving the DSO party, e.g., all amulet transactions, are sent to all SV nodes hosting it,
> so their cost on MainNet is likely higher by some percentage than the numbers below.

##### Protocol-Mandated Messages Made Free by This CIP

| Message | Traffic cost | $-cost | Frequency |
|---|---|---|---|
| ACS commitment | 0.42–0.47 KB per counter-participant | $0.03 | every 30 min per counter-participant, i.e., about $1.30 per day per counter-participant |
| Time proof | 0 KB (free in PV37 and lower) | $0.00 | on demand |

Confirmation responses are not listed, as they are already free since [CIP-0104](../cip-0104/cip-0104.md#free-protocol-conformant-confirmation-responses).

##### Background Daml Transactions Paid by Validators

The [free traffic rate](#free-traffic-rate-for-background-traffic) is sized to pay for the status reports and metadata updates;
reward collection pays for itself.

| Transaction | Traffic cost | $-cost | Frequency |
|---|---|---|---|
| Status report (`ValidatorLicense_ReportActive`) | 3.3 KB | $0.20 | hourly at the time of writing ($4.80 per day), daily after this CIP ($0.20 per day) |
| Metadata update (`ValidatorLicense_UpdateMetadata`) | 3.4 KB | $0.20 | on version or contact point changes |
| Reward collection and amulet merging | 4.6–13.3 KB | $0.28–$0.80 | when rewards are available; cost grows with the number of collected coupons and merged amulet contracts |

##### Operator-Initiated Daml Transactions Paid by Validators

| Transaction | Traffic cost | $-cost |
|---|---|---|
| Traffic purchase (`AmuletRules_BuyMemberTraffic`) via the wallet or the top-up automation | 7.2 KB | $0.43 |
| Token standard transfer to the traffic purchase party | 4.6–5.2 KB | $0.28–$0.31 |
| Onboard a wallet user (party allocation, `WalletAppInstall`, and `ValidatorRight`) | 0.47 + 3.2 + 3.1 KB | $0.40 |
| Create a transfer preapproval (`AmuletRules_CreateTransferPreapproval`) | 6.7 KB | $0.40 |
| Set up an external party with a transfer preapproval (proposal and acceptance) | 7.2 + 4.1 KB | $0.68 |
| Renew a transfer preapproval (`TransferPreapproval_Renew`) | 8.0 KB | $0.48 |

##### Topology Transactions Paid by Validators

| Transaction | Traffic cost | $-cost |
|---|---|---|
| Party allocation (`PartyToParticipant`) | 0.45–0.47 KB | $0.03 |
| External party key registration (`PartyToKeyMapping`) | 0.42–0.44 KB | $0.03 |
| Namespace delegation (`NamespaceDelegation`) | 0.40 KB | $0.02 |
| Synchronizer trust certificate (`SynchronizerTrustCertificate`) | 0.45 KB | $0.03 |
| Package vetting (`VettedPackages`) | 2.4–7.3 KB, depending on the number of vetted packages | $0.14–$0.44 |

##### Onboarding a New Validator

These costs were measured on a fresh validator node that receives CC and buys traffic with it from its own wallet,
and read from the sequencer's logs.
The validator node did not send a status report during the measurement.

| Step | Traffic cost | $-cost |
|---|---|---|
| Start the validator node: vet the Splice packages (2 vetting changes: 2.7 + 7.2 KB), allocate the validator party (0.46 KB), install the validator's wallet (`WalletAppInstall`: 3.2 KB, `ValidatorRight`: 3.1 KB), and update its synchronizer trust certificate (0.45 KB) | 17.1 KB | $1.03 |
| Receive CC by accepting a two-step transfer offer | 9.5 KB | $0.57 |
| Receive CC by creating a transfer preapproval via the wallet (proposal and acceptance); the transfer itself is paid by the sender | 2.9 + 6.7 KB | $0.58 |
| Buy traffic via the wallet (create a `BuyTrafficRequest` and complete it with `AmuletRules_BuyMemberTraffic`) | 3.2 + 7.2 KB | $0.62 |
| **Total, receiving CC by a two-step transfer** | **37.0 KB** | **$2.22** |
| **Total, receiving CC by a transfer preapproval** | **37.1 KB** | **$2.23** |
| Merge the received amulets, if there are several (not included in the totals) | 6.5 KB | $0.39 |

##### Typical User Transactions for Reference

| Transaction | Traffic cost | $-cost |
|---|---|---|
| Preapproved CC transfer | 5.2 KB | $0.31 |
| Two-step CC transfer: create offer | 4.6–5.2 KB | $0.28–$0.31 |
| Two-step CC transfer: accept, reject, or withdraw offer | 7.9–9.5 KB | $0.47–$0.57 |
| DvP trade: create trade | 3.2 KB | $0.19 |
| DvP trade: allocate assets (per party) | 14.8–17.3 KB | $0.89–$1.04 |
| DvP trade: settle | 22.5 KB | $1.35 |

#### Validator Status Reports

At the time of writing, validator nodes send status reports hourly
using the `ValidatorLicense_ReportActive` choice on their validator license.
They inform the network about the availability and the version of the validator nodes.

Each status report costs about 3.3 KB of traffic, or $0.20
(see [Background Daml Transactions Paid by Validators](#background-daml-transactions-paid-by-validators)).
Sent hourly, they cost each validator about $4.80 per day, which is about 14 times what the free traffic rate provides.

They only update the `lastActiveAt` field of the validator license, for which daily granularity is sufficient.

### Bootstrapping Problem Solved on MainNet

Free traffic was introduced to solve a bootstrapping problem:
buying traffic requires CC, and using CC requires traffic.
This problem is now solved on MainNet.

Validator operators can reliably bootstrap the traffic balance of a validator in two ways:

1. By buying traffic from another validator that they operate.
2. By using a token standard wallet to make a [token standard transfer to the traffic purchase party](https://docs.canton.network/global-synchronizer/deployment/synchronizer-traffic#buying-traffic-with-a-token-standard-transfer).

Token standard wallets are widely available,
so every operator can bootstrap their first validator the second way.
The transfer costs the sending wallet's validator about 5 KB of traffic, or $0.31.
This matches the DoS protection proposed in [CIP-0128](https://github.com/canton-foundation/cips/pull/274),
which requires new validators to have sufficient traffic to connect to the network.

They may also be able to bootstrap it without outside help,
by receiving CC on the new validator and buying traffic with it, using the validator's free base-rate traffic.
This only works if that free traffic covers it.
A new validator starts with a full burst of 100 KB.
In our measurements (see [Onboarding a New Validator](#onboarding-a-new-validator)),
starting the validator node, receiving CC, and buying traffic with that CC
consumed about 37 KB in total, or about 40 KB including a first status report.
Onboarding thus fits into the burst amount in these measurements.
The actual costs vary, though, e.g., with the packages to vet and the size of the network,
and an exhausted burst refills at only about 5.6 KB per day.
Validator operators should therefore be prepared to use one of the two reliable ways.

### Test Networks

TestNet should be configured as close to MainNet as possible to reduce testing gaps.
We therefore set the base-rate traffic limits on TestNet to the same values as on MainNet.
TestNet CC has no value, though, so validator operators cannot be expected to own enough of it to buy traffic.
The traffic faucet fills this gap:
validator operators get traffic the same way as on MainNet, by requesting traffic purchases,
without having to acquire CC first.

DevNet is different: as part of their automated testing, the SVs regularly spin up new nodes.
To avoid disrupting these workflows unnecessarily, the free traffic rate on DevNet stays as it is.

### Free ACS Commitments

Validators send ACS commitments every 30 minutes without user action,
one to each counter-participant.
At about 0.45 KB each, this is 0.45 KB × 48 = 21.6 KB,
or about $1.30, per day per counter-participant.
A validator with 100 counter-participants would thus pay about $130 per day,
which is about 650 times the cost of its daily status report.

Because the protocol requires them and their cost grows with the number of counter-participants,
paying for them would penalize well-connected validators.
We therefore treat them like confirmation responses: free and rate-limited.

### Rate-Limited Time Proofs

In PV37 and lower, time proofs are free, but not rate-limited, which makes them a vector for abusing sequencer capacity.
Rate-limiting them closes this gap, while keeping them free,
as validators need them as part of the protocol.
Time proofs are expected to be replaced by sequencer-issued heartbeats in the future.

### Sizing the Free Traffic Rate

The free traffic rate is sized to pay for a validator's background traffic,
i.e., the traffic it needs to stay operational and to upgrade Splice:

| Item | Cost per month |
|---|---|
| Daily status reports | $6.00 |
| Monthly Splice Daml package upgrade (1–4 package vetting changes and a metadata update) | $0.35–$1.96 |
| **Total** | **$6.35–$7.96** |

This is within the $10.00 per 30 days of free traffic.
The remaining 20–37% is headroom for future changes to the background traffic of validators.

The burst amount of 100 KB bounds how much of this free traffic a validator can use at once.
It covers a Splice upgrade (up to about 33 KB) at once,
and the onboarding of a new validator as measured (about 40 KB)
(see [Bootstrapping Problem Solved on MainNet](#bootstrapping-problem-solved-on-mainnet)).
The burst window of 18 days then yields a free traffic rate of about 5.6 KB per day.
Protocol-mandated messages such as ACS commitments are free.

### Operator-Paid Traffic for Other Transactions

Reward collection pays for itself, as it mints the collected rewards.
A collection costs $0.28–$0.80, so it is economical once the collected rewards exceed that cost.

Other topology transactions, e.g., for party allocation or vetting application packages, are initiated by the validator node operator.
Their cost is small: about $0.03 per party allocation and $0.14–$0.44 per package vetting change.
It is part of the operational cost of running a validator node.

### Transfer Preapprovals Use Purchased Traffic

[CIP-0119](../cip-0119/cip-0119.md) allows creating and renewing preapprovals
using only traffic.
Validator operators pay for this traffic like for other operator-initiated transactions:
about $0.40 to create a preapproval and $0.48 to renew it.
They are best placed to decide which preapprovals are worth paying for, and for how long.

Furthermore, validator operators can create preapprovals with extended expiry periods
at a rate of $1 per year for each preapproval.
Users whose validator operators do not create extended preapprovals can create their own at the same rate.

### Alternatives Considered

- **Lower the free traffic rate immediately.**
  Rejected, as it gives the ecosystem no time to adjust.
- **Have validators pay for ACS commitments.**
  Rejected, as their cost grows with network size,
  making well-connected validators expensive to run for protocol-required traffic.
- **Set the free traffic rate to zero.**
  Rejected, as every validator would have to buy traffic just to stay operational and to upgrade Splice,
  while the farming potential of the proposed free traffic rate is small.

## Backwards Compatibility

### Recommendations for Validator Operators

The free traffic rate covers a validator's background traffic.
For other traffic, we recommend that validator operators:

1. Enable the validator app's [top-up automation](https://docs.canton.network/global-synchronizer/deployment/synchronizer-traffic#buying-traffic-with-the-validator-app’s-top-up-automation)
   and keep enough CC on the validator to buy traffic.
   It is disabled by default (`targetThroughput = 0`).
2. Keep CC in a wallet on a different validator
   as a recovery path for buying traffic for their own validator.

On TestNet, the [traffic faucet](#traffic-faucet-on-testnet)
lets validator operators onboard a validator without access to a wallet.
On DevNet, the free traffic rate stays as it is.

## Reference Implementation

Lowering the free traffic rate is enacted via SV votes on `AmuletConfig`.
The SV app's synchronizer parameter reconciliation already propagates `burstAmount` and `burstWindow`
to Canton's `maxBaseTrafficAmount` and `maxBaseTrafficAccumulationDuration`, so no code change is needed for it.

Free rate-limited ACS commitments and rate-limited time proofs are implemented in Canton and roll out with PV38.

Splice is changed as follows:

- The SV app sets the ACS commitment and time proof rate limits chosen by the SV operators in the synchronizer parameters.
- The validator app sends status reports on its `ValidatorLicense` daily instead of hourly.


## Copyright

This CIP is licensed under CC0-1.0: [Creative Commons CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/)

## Changelog

- 2026-12-03: revised draft. Main changes:
  - rollout in a single step with PV38
  - add traffic faucet for TestNet and keep the free traffic rate on DevNet
  - add measured traffic costs of validator operations and use them to justify daily status reports
  - add the expected monthly background traffic cost of a validator, including Splice upgrades
  - replace setting the free traffic rate to zero by a lower free traffic rate of a 100 KB burst that refills every 18 days, which pays for the background traffic of a validator
  - add measured traffic costs of onboarding a new validator
