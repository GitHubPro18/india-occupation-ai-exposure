# Six Indian occupations in ESCO and O*NET, with their AI exposure

**Method.** I matched each description to an ISCO-08 group first, then to an ESCO occupation and an O*NET-SOC code, checking codes and titles against ESCO v1.2.1 (downloaded classification) an O*NET-SOC occupation list and the O*NET summary pages. I also verified the ESCO and O*NET-SOC mappings by manual inspection of the ESCO v1.2.1 dataset and the O*NET occupation pages. Confidence is my judgement of the chance that a careful coder would accept both codes. It is not a measured or calibrated probability. It is high where title, tasks and ISCO-08 group all agree, and lower where ESCO has no exact occupation or its group differs from the job's. Exposure comes from the ILO 2025 GenAI index (mean task score, 0 to 1, by ISCO-08 group), cross-checked with Eloundou et al. 2023 (β, human and GPT-4 ratings, by O*NET code).

| Occupation | ESCO | O*NET-SOC | Conf. | ILO 2025 | β human / GPT-4 |
|---|---|---|---|---|---|
| Software developer | 2512.4 | 15-1252.00 | 0.90 | 0.53 (Gradient 3) | 0.45 / 0.87 |
| Primary school teacher | 2341.1 | 25-2021.00 | 0.95 | 0.26 (not exposed) | 0.31 / 0.31 |
| Auto-rickshaw driver | 8322.7 | 53-3054.00 | 0.45 | 0.25 (minimal), group 8321 | 0.25 / 0.28 |
| Tailor (darzi) | 7531.5 | 51-6052.00 | 0.85 | 0.15 (not exposed) | 0.07 / 0.09 |
| Data entry operator | 4132.1 | 43-9021.00 | 0.95 | 0.70 (Gradient 4) | 0.50 / 0.89 |
| Agricultural labourer | 9213.1 | 45-2092.00 | 0.60 | 0.09 (not exposed), group 9211 | 0.07 / 0.14 |

**Where the mappings strain**

- **Auto-rickshaw driver.** ISCO-08 puts motorised rickshaw drivers in 8321 (motorcycle drivers), but the only ESCO occupation there is motorcycle delivery person. I chose ESCO *taxi driver* (8322.7) for the work done, knowing its group is wrong for the vehicle. O*NET *Taxi Drivers* covers cruising for fares and routine maintenance, but assumes taxicabs or cars and usually metered fares. Three-wheelers, daily rental and local permit rules do not carry over.
- **Agricultural labourer.** The description is ISCO 9211 (crop farm labourer), but ESCO's closest general occupation, *crop production worker*, is coded 9213.1. The US profile covers planting and transplanting, but also nursery and greenhouse work, record-keeping, machinery repair and directing casual help. An Indian daily-wage labourer is usually that casual help. Lean-season non-farm work is missing.
- **Tailor.** ESCO also lists *dressmaker* (7531.2), for women's and children's clothing. A darzi does both. Piece-work for garment units is closer to machine operation (ISCO 815).
- **Teacher.** US elementary grades do not match classes 1 to 5 exactly. Multi-grade classrooms, mid-day meals and non-teaching government duties are not captured. Indian qualification rules differ from US licensing.
- **Software developer and data entry.** Titles transfer well. In India, "developer" can include testing and support roles, and "operator" posts often add office tasks and Indian-language typing.

**AI exposure, one line each**

- **Software developer:** substantial and uneven; coding tasks are reachable, though the two Eloundou ratings differ widely (ILO 2025; Eloundou).
- **Primary school teacher:** low overall; preparation and grading are more exposed than managing young children (ILO 2025).
- **Auto-rickshaw driver:** low to generative AI; ride-app dispatch and pricing algorithms matter and are not measured here (ILO 2025, group 8321).
- **Tailor:** very low to generative AI; machine automation in garment factories is a separate risk (ILO 2025).
- **Data entry operator:** highest of the six; typing and checking are directly automatable, especially with document scanning (ILO 2025).
- **Agricultural labourer:** very low to generative AI; farm machinery is the more relevant pressure, and it is outside this index (ILO 2025).

**How far to trust this.** Both indices measure what tasks AI could technically do, not expected job loss. They describe international or US task lists, not Indian workplaces, and ignore cost, electricity, connectivity and informality. The two agree closely on the ordering (Spearman 0.94 for either rating), but with six occupations that is only indicative, and the levels differ a lot for software and data entry. Indian unit codes in NCO 2015 and worker review of the task lists are outside what I checked here.
