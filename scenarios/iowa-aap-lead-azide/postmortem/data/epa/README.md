# EPA public air data, Nov. 25, 2026

`monitor-placement-brief/epa_fetch.py` downloaded these files on Nov. 26, 2026, 07:00 UTC
(1:00 a.m. CST). It took them from the public layers behind EPA's "Iowa Army Ammunition
Plant Response Data Viewer"
(https://experience.arcgis.com/experience/1ddcf8b9d8314971b00dac8893ae9cd6). EPA's
Nov. 25 news release links this viewer as its 5-minute air monitoring data
(https://www.epa.gov/newsreleases/epa-collects-over-1200-air-land-and-water-samples-ahead-iowa-army-ammunition-plant).

- `epa_xact_public_viewer.csv`: every record in the layer `IAAAP_Xact_Data_Public_Viewer`
  (335 records, four stations, 13:00 UTC Nov. 25 to 02:40 UTC Nov. 26; a few time stamps
  appear twice). The layer's fields are a time, a concentration in µg/m3 and a station.
  The layer does not name the substance measured or give a detection limit. EPA's release
  describes the data as its air monitoring for lead.
- `epa_air_stations.csv`: the 43 sites in the layer
  `Air_Sampling_and_Monitoring_Location`, with the instruments EPA lists at each. No
  results for these instruments were in the public layers at the time of the download.

This project computed the distances and bearings from the plant (40.825518, -91.266502).
These are EPA's preliminary real-time data as posted, not validated results. This is a
snapshot. EPA's layer continues to change, and a new run of the script replaces these
files.
