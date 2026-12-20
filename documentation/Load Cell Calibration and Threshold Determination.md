# Load Cell Calibration Equation

**Created by:** A.J. Brown  
**Date:** 28 August 2024  
**Contact:** Ansley.Brown@colostate.edu  

---

## Generic Form of the Load Cell Calibration Equation

$$ \alpha \ \left(\frac{\text{kg}}{\text{mV}/V}\right) \left(\frac{1\,\text{m}^3}{1000\ \text{kg}}\right) \left(\frac{1}{\beta\ \text{m}^2}\right) \left(\frac{1000\,\text{mm}}{1.0\,\text{m}}\right) = 151.09 \ \left(\frac{\text{mm}}{\text{mV}/V}\right) $$

**Where:**
- **α** is the load cell conversion coefficient (i.e., mV/V to kg), which is the slope of the linear calibration equation relating mV/V to kg of weight on the lysimeter from a standard weight
- **β** is the effective surface area of the lysimeter
- Assumes water density = **1000 kg/m³**

---

## CSU AVRC Lysimeters (Provided by Lane Simmons, 18 August 2024)

### Calibration Results (2021)

- **Large Lysimeter (LL)**  
  - Slope (α): 699.5922 kg/mV/V  
  - Effective Area (β): 9.181 m²  
  - Conversion Factor: **76.20 mm/mV/V**

- **Small Lysimeter (SL)**  
  - Slope (α): 368.5381 kg/mV/V  
  - Effective Area (β): 2.341 m²  
  - Conversion Factor: **157.43 mm/mV/V**

---

## Summary Table

| Lysimeter | Slope (lbs/mV/V) | Slope α (kg/mV/V) | Surface Area β (m²) | Conversion Factor (mm/mV/V) |
|-----------|------------------|-------------------|----------------------|------------------------------|
| Large     | 1542.337         | 699.5922          | 9.181                | 76.20                        |
| Small     | 812.488          | 368.5381          | 2.341                | 157.43                       |

## Choosing the non-standard event threshold

Start with the smallest depth your rain gauge records per tip. The default of **0.254 mm** corresponds to 0.01 inch. The detector checks the net weight gain between consecutive input readings before aggregation. It flags a gain only when it exceeds the threshold. An increase exactly equal to the threshold does not trigger a flag. A gauge tip is a useful reference for choosing the threshold, but the lysimeter alone cannot identify the cause of a gain.

The package converts the chosen depth once per run using the same calibration as the ET calculation.

`threshold (mV/V) = threshold (mm) / calibration factor (mm per mV/V)`

| Preset | Calibration factor (mm per mV/V) | Water gain (mm) | Signal threshold (mV/V, rounded) |
| --- | ---: | ---: | ---: |
| Large | 76.20 | 0.254 | 0.00333333 |
| Small | 157.43 | 0.254 | 0.00161344 |

The conversion uses the full calibration factor, including any custom slope and surface area. Both thresholds appear in the run report. Manual event labels take precedence over automatic flags. The subsequent ET noise filter has separate rules.

Use `threshold_mm` in Python or `--threshold_mm` on the command line. For earlier analyses that specified an electrical threshold, retain `threshold` or `--threshold` in mV/V. Supply only one unit. For example, the former large lysimeter setting of 0.0034 mV/V corresponds to 0.25908 mm at 76.20 mm per mV/V.
