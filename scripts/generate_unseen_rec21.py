import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
from dataclasses import asdict

from src.data_gen.generate_synthetic_data import (
    SyntheticTraineeSpec,
    _render_application_form,
    _render_aadhaar_card,
    _render_driving_licence,
)
from src.utils.privacy import mask_aadhaar

output_dir = Path("data/unseen_test/REC-21")
output_dir.mkdir(parents=True, exist_ok=True)

spec = SyntheticTraineeSpec(
    sr_no=21,
    record_id="REC-21",
    condition="Unseen clean record",
    location="Kochi",
    name_form="Meera Nair",
    name_aadhaar="Meera Nair",
    name_dl="Meera Nair",
    aadhaar_raw="999988887421",
    dob_form="19-04-1997",
    dob_aadhaar="19-04-1997",
    dob_dl="19-04-1997",
    gender="Female",
    phone="9000007421",
    assessment_date="05-12-2026",
    licence_number_form="KL0720220007421",
    licence_number_dl="KL0720220007421",
    licence_type="LMV",
    licence_expiry_date="19-06-2042",
    expected_status="Verified",
    expected_reason="All validations and cross-document checks passed",
)

_render_application_form(spec, output_dir / "application_form.png")
_render_aadhaar_card(spec, output_dir / "aadhaar_card.png")
_render_driving_licence(spec, output_dir / "driving_licence.png")

ground_truth = {
    "record_id": "REC-21",
    "expected_fields": {
        "Location": "Kochi",
        "Name": "Meera Nair",
        "Aadhaar Number": mask_aadhaar(spec.aadhaar_raw),
        "Date of Birth": "19-04-1997",
        "Gender": "Female",
        "Phone Number": "9000007421",
        "Assessment Date": "05-12-2026",
        "Licence Number": "KL0720220007421",
        "Licence Type": "LMV",
        "Licence Expiry Date": "19-06-2042",
        "Check Status": "Verified",
    },
}

(output_dir / "ground_truth.json").write_text(
    json.dumps(ground_truth, indent=2),
    encoding="utf-8",
)

print("REC-21 unseen test documents generated successfully!")
print("Location:", output_dir.resolve())
print("Files:")
for file in output_dir.iterdir():
    print("-", file.name)
