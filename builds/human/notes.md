#Human build notes

Sairaj: S1, T1, T2
    Start: 2026-11-12 16:15
    Finish: 2026-11-12 20:23

Design decisions
- One RemovalResult per TDB row, linked to shared TreatmentProcess and Study nodes
- Substances reuse existing SAWGraph DSSTox IRIs via the crosswalk
- Scale modeled as named individuals (FullScale, BenchScale, PilotScale, OtherScale) with a map in the mapping
- waterType kept as a string literal (not individuals) for simplicity

Question paths

S1: Private wells in Cumberland County with PFOS above the federal limit
Uses only existing SAWGraph data, no new classes needed.
SamplePoint → coso:ofFeatureType → me_egad:featureType.PWSW
SamplePoint → kwg-ont:sfWithin → town geoId starting with "23005"
SamplePoint ← coso:observedAtSamplePoint ← Observation
Observation → coso:ofDSSToxSubstance → dsstox:DTXSID3031864 or dsstox:DTXSID80108992
Observation → coso:hasResult → Result → coso:measurementValue > 4.0 (unit:NanoGM-PER-L)

T1: Treatment processes with reported removal results for PFOS
RemovalResult → ext:ofSubstance → dsstox:DTXSID3031864 (PFOS)
RemovalResult → ext:removalValue → (exists)
RemovalResult → ext:usedProcess → TreatmentProcess → rdfs:label → ?processName
SELECT DISTINCT ?processName

T2: Highest PFOA percent removal by ion exchange at full scale, and which study
RemovalResult → ext:ofSubstance → dsstox:DTXSID8031865 (PFOA)
RemovalResult → ext:usedProcess → TreatmentProcess (label = "Ion Exchange")
RemovalResult → ext:hasScale → ext:FullScale
RemovalResult → ext:removalType → "Percent Removal"
RemovalResult → ext:removalValue → MAX(?value)
RemovalResult → ext:fromStudy → Study → ext:author, ext:year

Couldn't model
- Nothing identified so far; all TDB columns needed for the six questions are covered.