#!/usr/bin/env bash
# Downloads the TMYx 2011-2025 hourly weather files used by the model into ./weather
set -euo pipefail
B=https://climate.onebuilding.org/WMO_Region_2_Asia/IND_India
mkdir -p weather && cd weather
for f in MH_Maharashtra/IND_MH_Mumbai-Shivaji.Intl.AP.430030_TMYx.2011-2025.zip \
         TN_Tamil_Nadu/IND_TN_Chennai.Intl.AP.432790_TMYx.2011-2025.zip \
         WB_West_Bengal/IND_WB_Kolkata-Bose.Intl.AP.428090_TMYx.2011-2025.zip \
         DL_Delhi/IND_DL_New.Delhi-Safdarjung.AP.421820_TMYx.2011-2025.zip \
         GJ_Gujarat/IND_GJ_Ahmedabad.Intl.AP.426470_TMYx.2011-2025.zip; do
  curl -sSfL -O "$B/$f"
  unzip -o -q "$(basename "$f")" '*.epw'
done
ls -1 *.epw
