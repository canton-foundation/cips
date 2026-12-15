# cips

Global Synchronizer CIPs

## Tokenomics

Early tokenomics CIPs (cip-0001–0003, cip-0020, cip-0024) set the original reward/tranche structure for SVs and validators bringing in apps or validators. Later changes include:

- **cip-0078** "Canton Coin Fee Removal" and **cip-0047** "Featured App Activity Markers" — removed/restructured CC transfer fees and app-activity accounting.
- **cip-0098** — capped per-transaction application rewards at $1.50.
- **cip-0104** "Traffic-Based App Rewards" and **cip-0120** "Traffic-Based Validator Rewards" — shift the reward basis toward synchronizer traffic.
- **cip-0116** "Featured App Staking" and **cip-0119** "Free CC Transfer-Preapproval Base Duration" — recent tokenomics refinements.
- **cip-0073** "Weighted Validator Liveness Rewards" and **cip-0096** "Removing Liveness Rewards from Validator Rewards Pool" — liveness rewards added, then partly rolled back.
- **cip-0105** "SV Locking & Long-Term Commitment Framework" — ties SV weight to locked CC commitments (the trigger cip-0111's weight-reduction process references).
- **cip-0082** "Establish a 5% Development Fund" and **cip-0100** "Governance of the CIP-0082 Development Fund" — a 5% pro-rata share of future CC mint emissions routed to a Foundation-governed fund, with its spend process run by the CF Tech & Ops Committee.

## Governance

Several CIPs define the governance mechanics:

- **cip-0021** — created the Featured Application and Validator Committee (FAV-C), an SV subgroup that vets and votes on Featured Application designations.
- **cip-0045** — "SV Operating Requirements": any SV with reward weight above 2.5 must run its own SV node within 6 months instead of relying on the GSF multitenant node, or face forced reduction of its weight to 1.
- **cip-0111** — the formal process for reducing an SV's weight, partial or to zero, covering "Ghost SV" milestone failures, inactivity, and SV-locking violations (see cip-0105 under Tokenomics). Routes through the Tokenomics Working Group / Accountability Committee, an off-chain ratification vote, then an onchain "Update SV Reward Weight" vote.
- **cip-0050** — withdrawn proposal on gating validator growth through trusted operators.

## Token Standards

- **cip-0056** "Canton Network Token Standard" — the foundational token interoperability standard. Defines six Daml/HTTP API pairs (token metadata, holdings, transfer instruction, allocation, allocation request, allocation instruction) so any wallet or app can interoperate with any registry or asset without asset-specific code. Supports Free-of-Payment (FOP) transfers and Delivery-vs-Payment (DVP) atomic settlement via time-boxed allocations.
- **cip-0112** "Canton Network Token Standard V2" — a backward-compatible evolution of cip-0056 for TradFi/DeFi convergence: privacy-preserving batch settlement, an `Account` type replacing bare `Party` (supports custodian/provider multi-tier holding chains), configurable multi-party executors, committed allocations enabling iterated settlement, and a new `EventLog` interface for transaction-history parsing.
- **cip-0103** "dApp Standard", **cip-0107** "24h Submission Delay for End-User CC Transactions", **cip-0117** "Logical Synchronizers", **cip-0064** "Delegateless Automation", **cip-0068** "Bootstrap network from non-zero round", **cip-0062**/**cip-0089** (Synchronizer Migrations) — other Standards Track / protocol-infrastructure CIPs.

| Number| Layer | Title| Author| Type| Status|
|--------------------------------|-------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------|-------------------|------------|
| [cip-0000](cip-0000/cip-0000.md)   |  | CIP Process   | Wayne Collier | Process | Active |
| [cip-0001](/cip-0001/cip-0001.md) |  | Replace the SV tranche time delays with a weighted reward  | Eric Saraniecki| Tokenomics   | Final |
| [cip-0002](/cip-0002/cip-0002.md) |  | Minor adjustments to the Tokenomics variables to fine tune BME tokenomics | Eric Saraniecki| Tokenomics   | Replaced |
| [cip-0003](/cip-0003/cip-0003.md) |  | Distribute Canton Coin rewards to any Validator on the Network which is live and can claim its rewards quickly...| Eric Saraniecki| Tokenomics   | Final |
| [cip-0006](/cip-0006/cip-0006.md) |  | Define the process of distributing and approving  | Eric Saraniecki| Process | Active |
| [cip-0007](cip-0007/cip-0007.md) |  | SVs can earn extra SV reward weight when bringing Validators or apps to the Canton Network | Eric Saraniecki| Tokenomics   | Replaced |
| [cip-0008](cip-0008/cip-0008.md) |  | Update and Refinement to CIP-0002  | Wayne Collier, Moritz Kiefer | Tokenomics   | Replaced |
| [cip-0009](cip-0009/cip-0009.md) |  | Add Broadridge as a T1 (weight 10) Super Validator| Eric Saraniecki| Governance   | Final |
| [cip-0010](cip-0010/cip-0010.md) |  | LCV have met all their requirements to be a T1 Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0011](cip-0011/cip-0011.md) |  | IEU have decided to forgo SV minting rights | Eric Saraniecki| Governance   | Final |
| [cip-0012](cip-0012/cip-0012.md) |  | Minor adjustments to Canton Coin processing, and Operational configuration, on the Global Synchronizer  | Wayne Collier, Moritz Kiefer | Standards Track   | Final |
| [cip-0013](cip-0013/cip-0013.md) |  | Correct an error in the Daml models controlling the re-onboarding process for Super Validators who have been removed from the quorum| Wayne Collier, Moritz Kiefer | Standards Track   | Final |
| [cip-0014](cip-0014/cip-0014.md) |  | Complete additional enhancements to the Scan API to facilitate tax accounting  | Eric Saraniecki| Governance   | Final |
| [cip-0015](cip-0015/cip-0015.md) |  | Add Copper as a T3 (weight 1) Super Validator| Eric Saraniecki| Governance   | Final |
| [cip-0016](cip-0016/cip-0016.md) |  | Add Dfns as a T3 (weight 1) Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0017](cip-0017/cip-0017.md) |  | Add MPCH as a T3 (weight 1) Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0018](cip-0018/cip-0018.md) |  | Add Tradeweb as a T1 (weight 10) Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0019](cip-0019/cip-0019.md) |  | Add 7RIDGE as a T1 (weight 10) Super Validator. 7RIDGE is used as a placeholder to represent the NewCo until the entity name is finalized.| Chris Zuehlke| Governance   | Final |
| [cip-0020](cip-0020/cip-0020.md) |  | Update and Refinement to CIP-0002  | Eric Saraniecki| Tokenomics   | Final |
| [cip-0021](cip-0021/cip-0021.md) |  | Introduce Featured Application and Validator Committee (FAV-C)  | Chris Zuehlke| Governance   | Active |
| cip-0023 |  | Proposal to form a Super Validator Operations committee (the Committee)...| Eric Saraniecki| Governance   | Withdrawn |
| [cip-0024](cip-0024/cip-0024.md) |  | SVs and Validators can earn SV reward weight when bringing Validators or apps to the Canton Network.  | Eric Saraniecki| Tokenomics   | Final |
| [cip-0025](cip-0025/cip-0025.md) |  | CIP-0006 and CIP-0021 called for the formation of Validator and Featured App committees   | Eric Saraniecki| Governance   | Obsolete |
| [cip-0032](/cip-0032/cip-0032.md) | | Add Lukka as a Tier3 SV (Weight 1) | Eric Saraniecki| Governance   | Final |
| [cip-0033](/cip-0033/cip-0033.md) | | Add Strange Pixels as a Tier4 SV (Weight 0.5) | Eric Saraniecki| Governance   | Rejected |
| [cip-0034](/cip-0034/cip-0034.md) | | Add Proof Group as a Tier3 SV (Weight 1) | Eric Saraniecki| Governance   | Final |
| [cip-0035](/cip-0035/cip-0035.md) |  | Add Five North as a Tier2 SV (Weight 3) | Eric Saraniecki| Governance   | Final |
| [cip-0036](/cip-0036/cip-0036.md) | | Add Kiln as a Tier3 SV (Weight 1)| Eric Saraniecki| Governance   | Final |
| [cip-0037](cip-0037/cip-0037.md) |  | Add Obsidian as a Tier3 SV (Weight 1)   | Eric Saraniecki| Governance   | Final |
| [cip-0038](/cip-0038/cip-0038.md) |  | Add Hexagate as a Tier3 SV (Weight 1) | Eric Saraniecki| Governance   | Final |
| [cip-0039](/cip-0039/cip-0039.md) |  | Add Copper Clearloop as a Tier3 SV (Weight 1) | Eric Saraniecki| Governance   | Final |
| [cip-0040](/cip-0040/cip-0040.md) |  | Add Deribit as a Tier3 SV (Weight 1)   | Eric Saraniecki| Governance   | Final |
| [cip-0041](cip-0041/cip-0041.md) |  | Add Circle as a Weight 10 Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0042](cip-0042/cip-0042.md) |  | Stable Price per Canton Coin Transfer via Synchronizer Fees| Wayne Collier, Moritz Kiefer | Governance   | Active |
| [cip-0043](cip-0043/cip-0043.md) |  | Add TRM as a SV  |  Eric Saraniecki | Governance   | Final |
| [cip-0044](cip-0044/cip-0044.md) |  | Add Elliptic as a Tier4 SV (Weight 0.5)...  | Eric Saraniecki| Governance   | Final |
| [cip-0045](cip-0045/cip-0045.md) |  | SV Operating Requirements| Eric Saraniecki| Governance   | Active |
| [cip-0046](/cip-0046/cip-0046.md) |  | Add Coin Metrics as a Weight 1 Super Validator | Eric Saraniecki| Governance   | Final |
| [cip-0047](cip-0047/cip-0047.md) |  | Featured App Activity Markers| Moritz Kiefer | Tokenomics   | Final |
| [cip-0048](/cip-0048/cip-0048.md) |  | Raising the Rewards Cap for Validators and Application Providers | Wayne Collier | Tokenomics  | Final |
| [cip-0049](/cip-0049/cip-0049.md) |  | Incentivizing Cold Backups for Super Validators to Enhance Network Resilience | Vinh Nguyễn | Governance   | Proposed |
| [cip-0050](/cip-0050/cip-0050.md) |  | Controlled Validator Growth Through Trusted Operators | Wayne Collier  | Process   | Withdrawn |
| [cip-0051](/cip-0051/cip-0051.md) |  | Streamline onchain governance votes | Itai Segall | Governance  | Final |
| [cip-0052](/cip-0052/cip-0052.md) |  | Add Monstera as an SV of Weight 5 | Eric Saraniecki | Governance   | Withdrawn |
| [cip-0053](/cip-0053/cip-0053.md) |  |  AngelHack as a Weight 2.5 SV | Eric Saraniecki | Governance   | Final |
| [cip-0054](/cip-0054/cip-0054.md) |  | Add Figment as a Weight 1 Super Validator | Eric Saraniecki, Jacob McCrum | Governance   | Final |
| [cip-0055](/cip-0055/cip-0055.md) |  | Add Bitwave as a Weight 1 SV | Eric Saraniecki | Governance   | Final |
| [cip-0056](/cip-0056/cip-0056.md) |  | Canton Network Token Standard | Simon Meier, Matteo Limberto, Moritz Kiefer | Standards Track   | Final |
| [cip-0057](/cip-0057/cip-0057.md) |  | Add Quantstamp as a Weight 1 Super Validator | Eric Saraniecki | Governance  | Final |
| [cip-0058](/cip-0058/cip-0058.md) |  | Add IntellectEU as Weight 1 SV |Christopher Kelly | Governance  | Final |
| [cip-0059](/cip-0059/cip-0059.md) |  | Add Woodside AI as an SV of Weight 10 | Eric Saraniecki | Governance  | Withdrawn |
| [cip-0060](/cip-0060/cip-0060.md) |  | Add Zero Hash as SV of Weight 7.5 | Eric Saraniecki | Governance  | Final |
| [cip-0061](/cip-0061/cip-0061.md) |  | Add Chainlink as a Super Validator of Weight 7.5 | Thodoris Karakostas | Governance  | Final |
| [cip-0062](/cip-0062/cip-0062.md) |  | Synchronizer Migration with Downtime to Splice 0.4.0 / Canton 3.3| Curtis Hrischuk| Standards | Final |
| [cip-0063](/cip-0063/cip-0063.md) |  | Add Kaiko as a Super Validator of Weight 6.5 | Ambre Soubiran | Governance  | Final |
| [cip-0064](/cip-0064/cip-0064.md) |  | Delegateless Automation | Julien Tinguely | Standards Track  | Final |
| [cip-0065](/cip-0065/cip-0065.md) |  | Add Layer Zero, Wormhole, and Chainlink as SVs at Weight 3 each  |	Eric Saraniecki| Governance  | Final |
| [cip-0066](/cip-0066/cip-0066.md) |  | Mint Canton Coin from Unminted/Unclaimed Pool | Jose Velasco| Tokenomics | Final |
| [cip-0067](/cip-0067/cip-0067.md) |  | One-Time Allocation of Historical Unclaimed Rewards to GSF| Eric W Saraniecki | Meta / Tokenomics  | Final |
| [cip-0068](/cip-0068/cip-0068.md) |  | Bootstrap network from non-zero round | Julien Tinguely | Standards Track | Final |
| [cip-0069](/cip-0069/cip-0069.md) |  | Add Ledger as an SV of Weight 5| Eric Saraniecki | Governance | Final |
| [cip-0070](/cip-0070/cip-0070.md) |  | Adjusting Reward Caps for Validators | Chris Zuehlke | Tokenomics | Withdrawn |
| [cip-0071](/cip-0071/cip-0071.md) |  | Add Ubyx as an SV of Weight 5| Tony McLaughlin| Governance | Final |
| [cip-0072](cip-0072/cip-0072.md) |  | Add Fireblocks as an SV of Weight 5 | Eric Saraniecki  | Governance | Final |
| [cip-0073](/cip-0073/cip-0073.md) |  | Weighted Validator Liveness Rewards for SV-Determined Parties| Moritz Kiefer | Tokenomics| Approved |
| [cip-0074](/cip-0074/cip-0074.md) |  | Add BitGo as an SV of Weight 5| Eric Saraniecki  | Governance | Approved |
| [cip-0075](/cip-0075/cip-0075.md) |  | Add Zodia as a SV with max weight 5| Eric Saraniecki  | Governance | Approved |
| [cip-0076](/cip-0076/cip-0076.md) |  | Hypernative as a Super Validator with a Weight of 1| Alex Rabke | Governance | Final |
| [cip-0077](/cip-0077/cip-0077.md) |  | Add Taurus as an SV of Weight 5 | Victor Busson | Governance | Approved |
| [cip-0078](/cip-0078/cip-0078.md) |  | Canton Coin Fee Removal| Simon Meier | Tokenomics | Final |
| [cip-0079](/cip-0079/cip-0079.md) |  | SV Readiness — Demonstrate Third-Party Price Feed Integration for CC Listing|Eric Saraniecki | Governance | Approved |
| [cip-0080](/cip-0080/cip-0080.md) |  | Add Republic as an SV of Weight 6 | Luca Burlando | Governance | Final |
| [cip-0081](/cip-0081/cip-0081.md) |  | Add YZi Labs as Weight 10 SV |Eric Saraniecki | Governance | Approved |
| [cip-0082](/cip-0082/cip-0082.md) |  | Establish a 5% Development Fund (Foundation-Governed) |Eric Saraniecki | Governance | Final |
| [cip-0083](/cip-0083/cip-0083.md) |  | DTCC Super Validator Participation |Eric Saraniecki | Governance | Approved |
| [cip-0084](/cip-0084/cip-0084.md) |  | Tokenomics Committee to Recommend $/MB Price Tuning| Eric Saraniecki | Tokenomics | Approved |
| [cip-0085](/cip-0085/cip-0085.md) |  | Add Talos as Weight 6.5 SV |Anton Katz| Governance | Final |
| [cip-0086](/cip-0086/cip-0086.md) |  |ERC-20 Middleware and Distributed Indexer for Canton Network |Eric Saraniecki | Tokenomics | Approved |
| [cip-0087](/cip-0087/cip-0087.md) |  | Add Hex Trust as a Super Validator (Weight 3) | Giorgia Pellizzari, Alessio Quaglini | Governance | Approved |
| [cip-0089](/cip-0089/cip-0089.md) |  |Synchronizer Migration with Downtime to Splice 0.5.0 / Canton 3.4|Curtis Hrischuk| Tokenomics | Final |
| [cip-0090](/cip-0090/cip-0090.md) |  |Onboard USDT0 to Canton — Outcome-Linked SV Weight (Max 10) |Eric Saraniecki | Governance | Approved |
| [cip-0091](/cip-0091/cip-0091.md) |  |Add Zenith as an SV of Weight 10|Norbert Vadas, Teemu Paivinen, Heslin Kim, Henri Kamarainen| Governance | Approved |
| [cip-0092](/cip-0092/cip-0092.md) |  |Controlled Transition to Dynamic Market Feeds Post-Listing of Canton Coin (CC)|Eric Saraniecki| Governance | Final |
| [cip-0093](/cip-0093/cip-0093.md) |  | Add Bosphorus SV (BSV) as a Super Validator (Max Weight 6) | Eric Saraniecki | Governance | Approved |
| [cip-0094](/cip-0094/cip-0094.md) |  | Add Blockdaemon as a Super Validator (weight 5.0) | Brad Turner, Demo Skalkotos, Jesse Farese | Governance | Approved |
| [cip-0095](/cip-0095/cip-0095.md) |  | Onboard Mesh to Canton — Outcome-Linked SV Weight (Max 10) | Jacob McCrum  | Governance | Approved |
| [cip-0096](/cip-0096/cip-0096.md) |  | Removing Liveness Rewards from Validator Rewards Pool | Chris Zuehlke, Andrew Bryan | Tokenomics | Approved |
| [cip-0097](/cip-0097/cip-0097.md) |  | Nasdaq Super Validator Participation | Eric Saraniecki | Governance | Approved |
| [cip-0098](/cip-0098/cip-0098.md) |  | Cap Per-Transaction Application Rewards at $1.50 | Eric Saraniecki | Tokenomics | Approved |
| [cip-0099](/cip-0099/cip-0099.md) |  | Zero Hash Modifications to Adoption Incentive  | Eric Saraniecki | Governance | Approved |
| [cip-0100](/cip-0100/cip-0100.md) |  | Governance of the CIP-0082 Development Fund  | Bernhard Elsner | Governance | Active |
| [cip-0102](/cip-0102/cip-0102.md) |  | Add Tharimmune as a SV of weight 4  | Mark Wendland  | Governance | Approved |
| [cip-0103](/cip-0103/cip-0103.md) |  | dApp Standard| Marc Juchli, Alexey Chyker, Eugene Birski| Standards Track | Approved |
| [cip-0104](/cip-0104/cip-0104.md) |  | Traffic-Based App Rewards | Simon Meier | Tokenomics | Approved|
| [cip-0105](/cip-0105/cip-0105.md) |  |Super Validator (SV) Locking & Long-Term Commitment Framework | Eric Saraniecki w/ Community Proposal| Tokenomics | Active |
| [cip-0106](/cip-0106/cip-0106.md) |  |Add QCP Group as a Super Validator (weight 5.0) | Yiannis Varelas, Eric Saraniecki | Governance | Approved |
| [cip-0107](/cip-0107/cip-0107.md) |  |24h Submission Delay for End-User CC Transactions | Simon Meier, Moritz Kiefer | Standards Track | Final |
| [cip-0108](/cip-0108/cip-0108.md) |  |Add Merkle Science’s Predictive Analytics as a Weight 1 SV | Dr. Justus Delp | Governance | Proposed |
| [cip-0109](/cip-0109/cip-0109.md) |  | Visa Super Validator Participation | Eric Saraniecki | Governance | Approved |
| [cip-0110](/cip-0110/cip-0110.md) |  | Add Apollo as max weight 7 SV | Yiannis Varelas | Governance | Approved |
| [cip-0111](/cip-0111/cip-0111.md) |  | Process for Reducing Super Validator Weight | Chris Zuehlke, Andrew Bryan, Alex Chen| Process | Approved |
| [cip-0112](/cip-0112/cip-0112.md) |  | Canton Network Token Standard V2 - Improvements for Privacy, Performance and Traditional Accounting | Bernhard Elsner Simon Meier | Standards Track | Approved |
| [cip-0113](/cip-0113/cip-0113.md) |  | Add Further Asset Management as a Super Validator (Weight 8.0) | Yiannis Varelas | Governance | Approved |
| [cip-0114](/cip-0114/cip-0114.md) |  | Digital Asset Treasury (DAT) SV Program | Mark Wendland w/ Community proposal | Tokenomics | Approved |
| [cip-0115](/cip-0115/cip-0115.md) |  | Add Societe Generale as a Super Validator (max weight 8) | Salim Nemouchi | Governance | Approved |
| [cip-0116](/cip-0116/cip-0116.md) |  | Featured App Staking | Eric Saraniecki | Tokenomics | Active |
| [cip-0117](/cip-0117/cip-0117.md) |  | Logical Synchronizers| Wayne Collier, Moritz Kiefer, Rafael Guglielmetti | Standards Track | Approved |
| [cip-0118](/cip-0118/cip-0118.md) |  | Add Franklin Templeton as a Super Validator (max weight 5) | Sandy Kaul | Governance | Approved |
| [cip-0119](/cip-0119/cip-0119.md) |  | Free Canton Coin Transfer-Preapproval Base Duration | Moritz Kiefer, Simon Meier | Tokenomics | Approved |
| [cip-0120](/cip-0120/cip-0120.md) |  | Traffic-Based Validator Rewards and Confirming Validator Incentives | David Richards, Simon Meier, Bernhard Elsner | Tokenomics | Proposed |
| [cip-0121](/cip-0121/cip-0121.md) |  | Shinhan Asset Management Super Validator Weight 10 |Eric Saraniecki | Governance | Approved |
| [cip-0122](/cip-0122/cip-0122.md) |  | Add TreasurySpring Management (Jersey) Limited as a Super Validator (max weight 4) | Matthew Longhurst | Governance | Approved |
| [cip-0123](/cip-0123/cip-0123.md) |  | Add a16z crypto as a Super Validator (Weight up to 10.0) | Eric Saraniecki | Governance | Approved |
| [cip-0124](/cip-0124/cip-0124.md) |  | London Stock Exchange Group (LSEG) Super Validator Participation | Bud Novin | Governance | Approved |
| [cip-0125](/cip-0125/cip-0125.md) |  | Add Paxos as a Super Validator (Weight 8.0) | Eric Saraniecki | Governance | Approved |
| [cip-0126](/cip-0126/cip-0126.md) |  | Marex Super Validator Weight 10 | Christiana Chong | Governance | Approved |
| [cip-0127](/cip-0127/cip-0127.md) |  | On-Chain Enforcement of FA and SV Locking | Jonathan D.K. Gibbons, Simon Meier  | Tokenomics | Approved |
| [cip-0129](/cip-0129/cip-0129.md) |  | Universal Burn and Synchronizer Pricing | Yiannis Varelas, Shaul Kfir | Tokenomics | Approved |
| [cip-0130](/cip-0130/cip-0130.md) |  | Nomura Super Validator Weight 10 | Eric Saraniecki | Governance | Approved |
| [cip-0131](/cip-0131/cip-0131.md) |  | Add CapConnect+ (CC+) as a Super Validator (Max Weight 5) | CapConnect+, Inc. | Governance | Approved |
| [cip-0132](/cip-0132/cip-0132.md) |  | Dedicated Synchronizer Paymaster Model | Moritz Kiefer  | Tokenomics | Approved |
| [cip-0133](/cip-0133/cip-0133.md) |  | Canton NFT Profile on Token Standard V2 | Boris Nelkin and Nick Mancuso | Standards Track | Approved |
| [cip-0134](/cip-0134/cip-0134.md) |  | Goldman Sachs Super Validator Weight 10 | Abeetha Pitigala | Governance | Approved |
| [cip-0135](/cip-0135/cip-0135.md) |  | Lower the Free Traffic Rate | Simon Meier, Bernhard Elsner | Tokenomics | Proposed |


