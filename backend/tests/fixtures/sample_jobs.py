"""15 realistic seeded two-wheeler repair records in Hinglish."""

from typing import Any

SAMPLE_JOBS: list[dict[str, Any]] = [
    {
        "vehicle_number": "UP32AB1234",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Vehicle won't start with self or kick",
        "diagnosis": "Dead spark plug with carbon deposit",
        "actions": [
            {"type": "change", "description": "Replaced dead spark plug and checked ignition coil"}
        ],
        "parts": [
            {"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 180.0}
        ],
        "labour_charge": 150.0,
        "total_amount": 330.0,
        "raw_transcript": (
            "Honda Activa 6G UP32AB1234 aayi thi, self aur kick dono se start nahi ho rahi thi. "
            "Check kiya toh spark plug dead tha, poora kaala pada tha. Naya spark plug 180 ka daala, "
            "labour 150 liya, total 330 hua."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "DL8SCX4421",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Vehicle won't start and engine stalls on throttle",
        "diagnosis": "Choked air filter blocking air intake",
        "actions": [
            {"type": "change", "description": "Replaced choked air filter and cleaned air box"}
        ],
        "parts": [
            {"name": "Air Filter", "quantity": 1, "unit": "piece", "price": 220.0}
        ],
        "labour_charge": 120.0,
        "total_amount": 340.0,
        "raw_transcript": (
            "Activa 6G DL8SCX4421 start nahi ho rahi thi aur race dete hi band ho rahi thi. "
            "Air filter poora dhool se jam tha. Naya air filter 220 ka lagaya, labour 120."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "MH12DE5590",
        "vehicle_model": "Hero Splendor+",
        "symptom": "Excessive chain slack and rattling noise from rear wheel",
        "diagnosis": "Loosened drive chain needing tension adjustment and lubrication",
        "actions": [
            {"type": "fix", "description": "Adjusted drive chain tension and aligned rear axle"},
            {"type": "clean", "description": "Cleaned chain sprocket and lubricated drive chain"},
        ],
        "parts": [],
        "labour_charge": 100.0,
        "total_amount": 100.0,
        "raw_transcript": (
            "Hero Splendor+ MH12DE5590 mein chain bahut dheeli ho gayi thi aur khat-khat awaaz aa rahi thi. "
            "Chain tight karke clean aur lube kiya, koi part nahi laga, labour 100 rupaye."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "KA05MN7812",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Rear brake not engaging properly and squeaking",
        "diagnosis": "Worn out rear brake shoe",
        "actions": [
            {"type": "change", "description": "Replaced worn rear brake shoe"},
            {"type": "clean", "description": "Cleaned rear brake drum dust"},
        ],
        "parts": [
            {"name": "Brake Shoe", "quantity": 1, "unit": "set", "price": 240.0}
        ],
        "labour_charge": 150.0,
        "total_amount": 390.0,
        "raw_transcript": (
            "Activa 6G KA05MN7812 ka peeche ka brake bilkul nahi lag raha tha aur awaaz kar raha tha. "
            "Brake shoe ghis gaya tha, drum saaf karke naya brake shoe set 240 ka daala, labour 150."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "UP16PQ3301",
        "vehicle_model": "Honda Dio",
        "symptom": "Headlight not working at night on low or high beam",
        "diagnosis": "Fused headlight bulb filament",
        "actions": [
            {"type": "change", "description": "Replaced fused headlight bulb and checked holder"}
        ],
        "parts": [
            {"name": "Headlight Bulb", "quantity": 1, "unit": "piece", "price": 160.0}
        ],
        "labour_charge": 80.0,
        "total_amount": 240.0,
        "raw_transcript": (
            "Honda Dio UP16PQ3301 ki headlight nahi jal rahi thi. Check kiya toh bulb fuse tha. "
            "Naya headlight bulb 160 ka daal diya, labour 80 liya."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "RJ14GH9087",
        "vehicle_model": "Bajaj Pulsar 150",
        "symptom": "Routine engine oil change service and rough shifting",
        "diagnosis": "Degraded old engine oil and dirty oil filter",
        "actions": [
            {"type": "change", "description": "Drained old oil and replaced engine oil and oil filter"}
        ],
        "parts": [
            {"name": "Engine Oil", "quantity": 1, "unit": "litre", "price": 450.0},
            {"name": "Oil Filter", "quantity": 1, "unit": "piece", "price": 90.0},
        ],
        "labour_charge": 150.0,
        "total_amount": 690.0,
        "raw_transcript": (
            "Bajaj Pulsar 150 RJ14GH9087 engine oil service ke liye aayi thi, gear tight lag rahe the. "
            "Purana oil nikaal ke 1 litre engine oil 450 ka aur oil filter 90 ka badla, labour 150."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "UP78KL2109",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Self starter not cranking and horn sounding weak",
        "diagnosis": "Weak 12V battery failing load test",
        "actions": [
            {"type": "change", "description": "Replaced weak battery and cleaned terminals"}
        ],
        "parts": [
            {"name": "Battery", "quantity": 1, "unit": "piece", "price": 1350.0}
        ],
        "labour_charge": 100.0,
        "total_amount": 1450.0,
        "raw_transcript": (
            "Activa 6G UP78KL2109 ka self nahi ghoom raha tha aur horn bhi dheema tha. "
            "Battery dead ho gayi thi, nayi battery 1350 ki daali aur terminal saaf kiye, labour 100."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "GJ01RT6644",
        "vehicle_model": "TVS Jupiter",
        "symptom": "Skidding on wet road due to bald tyres",
        "diagnosis": "Both front and rear tyres worn past tread limit",
        "actions": [
            {"type": "change", "description": "Replaced both front and rear tubeless tyres"}
        ],
        "parts": [
            {"name": "Tyre", "quantity": 2, "unit": "piece", "price": 1250.0}
        ],
        "labour_charge": 300.0,
        "total_amount": 2800.0,
        "raw_transcript": (
            "TVS Jupiter GJ01RT6644 ke dono tyre bilkul ghis chuke the, gaadi slip ho rahi thi. "
            "Dono naye tyre 1250 each ke daale aur labour 300 liya."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "HR26BC8811",
        "vehicle_model": "Hero Splendor+",
        "symptom": "Rough idle, missing at low RPM, and stalling at signals",
        "diagnosis": "Clogged carburetor pilot jet and dirt buildup",
        "actions": [
            {"type": "clean", "description": "Opened and cleaned carburetor jets and tuned idle screw"}
        ],
        "parts": [],
        "labour_charge": 250.0,
        "total_amount": 250.0,
        "raw_transcript": (
            "Hero Splendor+ HR26BC8811 signal pe band ho rahi thi aur idling rough thi. "
            "Carburetor khol ke jet saaf kiya aur tuning ki, koi naya part nahi laga, labour 250."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "UP32CD5432",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Clutch lever completely loose and unable to shift cleanly",
        "diagnosis": "Snapped clutch cable near lever end",
        "actions": [
            {"type": "change", "description": "Replaced snapped clutch cable and adjusted play"}
        ],
        "parts": [
            {"name": "Clutch Cable", "quantity": 1, "unit": "piece", "price": 140.0}
        ],
        "labour_charge": 120.0,
        "total_amount": 260.0,
        "raw_transcript": (
            "Honda Activa 6G UP32CD5432 ki clutch cable toot gayi thi. "
            "Nayi clutch cable 140 ki daal ke play set kiya, labour 120."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "MP09EF1177",
        "vehicle_model": "Honda Dio",
        "symptom": "Left indicator not blinking on dashboard or rear",
        "diagnosis": "Fused left indicator bulb",
        "actions": [
            {"type": "change", "description": "Replaced fused left indicator bulb"}
        ],
        "parts": [
            {"name": "Indicator Bulb", "quantity": 1, "unit": "piece", "price": 45.0}
        ],
        "labour_charge": 50.0,
        "total_amount": 95.0,
        "raw_transcript": (
            "Honda Dio MP09EF1177 ka left indicator nahi chal raha tha. "
            "Bulb fuse nikla, naya indicator bulb 45 ka lagaya, labour 50."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "BR01XY7702",
        "vehicle_model": "Hero Splendor+",
        "symptom": "Sticky throttle response and delayed acceleration return",
        "diagnosis": "Frayed accelerator cable sticking inside sleeve",
        "actions": [
            {"type": "change", "description": "Replaced frayed accelerator cable and lubricated grip"}
        ],
        "parts": [
            {"name": "Accelerator Cable", "quantity": 1, "unit": "piece", "price": 130.0}
        ],
        "labour_charge": 120.0,
        "total_amount": 250.0,
        "raw_transcript": (
            "Splendor+ BR01XY7702 ki accelerator cable phans rahi thi, wire chhil gayi thi. "
            "Nayi accelerator cable 130 ki daal di, labour 120."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "UP65MN9920",
        "vehicle_model": "Honda Activa 6G",
        "symptom": "Engine overheating warning in traffic",
        "diagnosis": "Low coolant level in reservoir",
        "actions": [
            {"type": "fix", "description": "Checked hoses for leaks and topped up coolant"}
        ],
        "parts": [
            {"name": "Coolant", "quantity": 300, "unit": "ml", "price": 150.0}
        ],
        "labour_charge": 100.0,
        "total_amount": 250.0,
        "raw_transcript": (
            "Activa 6G UP65MN9920 traffic mein garam ho rahi thi. "
            "Check kiya toh coolant kam tha, leakage nahi thi, 300 ml coolant 150 ka top up kiya, labour 100."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "TN09JK4018",
        "vehicle_model": "Bajaj Pulsar 150",
        "symptom": "Weak front disc braking and metallic grinding noise",
        "diagnosis": "Worn out front disc brake pads",
        "actions": [
            {"type": "change", "description": "Replaced worn front brake pads"},
            {"type": "clean", "description": "Cleaned disc caliper and rotor surface"},
        ],
        "parts": [
            {"name": "Brake Pad", "quantity": 1, "unit": "set", "price": 320.0}
        ],
        "labour_charge": 180.0,
        "total_amount": 500.0,
        "raw_transcript": (
            "Bajaj Pulsar 150 TN09JK4018 mein aage ke disc brake se awaaz aa rahi thi aur brake kam lag raha tha. "
            "Brake pad ghis gaye the, caliper saaf karke naya brake pad set 320 ka daala, labour 180."
        ),
        "language": "hinglish",
    },
    {
        "vehicle_number": "KA03UV3095",
        "vehicle_model": "TVS Jupiter",
        "symptom": "Periodic full service due at 10000 km",
        "diagnosis": "Scheduled full maintenance service",
        "actions": [
            {"type": "change", "description": "Changed engine oil, air filter, and spark plug"},
            {"type": "clean", "description": "Cleaned drive assembly and lubricated linkages"},
        ],
        "parts": [
            {"name": "Engine Oil", "quantity": 800, "unit": "ml", "price": 380.0},
            {"name": "Air Filter", "quantity": 1, "unit": "piece", "price": 210.0},
            {"name": "Spark Plug", "quantity": 1, "unit": "piece", "price": 170.0},
        ],
        "labour_charge": 350.0,
        "total_amount": 1110.0,
        "raw_transcript": (
            "TVS Jupiter KA03UV3095 full service ke liye aayi thi. 800 ml engine oil 380 ka, "
            "air filter 210 ka, aur spark plug 170 ka badla, saara checkup aur lube kiya, labour 350."
        ),
        "language": "hinglish",
    },
]
