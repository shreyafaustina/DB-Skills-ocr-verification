# Natural Language Query Examples (Measured Output)

## Q: Which trainees have licences expiring within the next 90 days?
Found **3** trainee(s) whose driving licence expires within 90 days.

| Sr No | Name | Location | Licence Number | Licence Expiry Date | Check Status |
| --- | --- | --- | --- | --- | --- |
| 8 | Deepak Shinde | Nagpur | MH3120170091208 | 20-01-2027 | Needs review |
| 15 | Meera Bhosale | Pune | MH1220180054115 | 10-01-2027 | Needs review |
| 18 | Gaurav Meena | Jaipur | RJ1420170062118 | 18-01-2027 | Needs review |

## Q: How many trainees belong to each training centre?
Trainee distribution grouped by training centre:

| Location | Trainee_Count |
| --- | --- |
| Jaipur | 3 |
| Nagpur | 3 |
| Pune | 3 |
| Ahmedabad | 2 |
| Bengaluru | 2 |
| Lucknow | 2 |
| Indore | 2 |
| Missing / Unknown | 2 |
| Luknow | 1 |

## Q: Which records require manual verification?
Found **8** record(s) marked **Needs review** for manual verification.

| Sr No | Name | Location | Check Status | Reason |
| --- | --- | --- | --- | --- |
| 8 | Deepak Shinde | Nagpur | Needs review | Driving licence expires within 90 days (20-01-2027; 63 days remaining) |
| 9 | Karthik Subramanian |  | Needs review | Form image is blurry (sharpness=1.06); Missing Location on Application Form (supporting docs show: aadhaar=Chennai, dl=Chennai); Missing phone number; Missing assessment date; Low OCR confidence (0.70) on licence type |
| 11 | Neha Verma | Luknow | Needs review | Location spelling mismatch: form='Luknow' vs aadhaar='Lucknow' |
| 12 | Sanjay Solanki | Indore | Needs review | Low OCR confidence (0.69) on Location; Unreadable/uncertain DOB on Form ('9861-01-80') vs Aadhaar ('08-10-1986') |
| 13 | Suresh Kumar Yadav | Jaipur | Needs review | Name spelling mismatch across documents: form='Suresh Kumar Yadav', aadhaar='Suresh K Yadav', dl='Suresh Kumar Verma' |
| 15 | Meera Bhosale | Pune | Needs review | Driving licence expires within 90 days (10-01-2027; 46 days remaining) |
| 17 | Ananya Natarajan |  | Needs review | Missing Location on Application Form (supporting docs show: aadhaar=Chennai, dl=Chennai) |
| 18 | Gaurav Meena | Jaipur | Needs review | Date of birth mismatch across documents (form='14-05-1989', aadhaar='14-05-1991', dl='14-05-1989'); Driving licence expires within 90 days (18-01-2027; 51 days remaining) |
