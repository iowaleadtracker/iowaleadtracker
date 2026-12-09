# A seismic record of the blast

`N4.N41A.00.HHZ_20261125T1440-1520Z.mseed` is the vertical seismogram (100 samples a
second, miniSEED, as served) from station N41A of the Central and Eastern US Network
(N4). The station is at Stronghurst, Illinois, 36.7 km from the two magazines. The record
is for 14:40 to 15:20 UTC on Nov. 25, 2026 (8:40 to 9:20 a.m. CST). This project
downloaded it on Nov. 30, 2026 from EarthScope's public archive:

    https://service.earthscope.org/fdsnws/dataselect/1/query?net=N4&sta=N41A&loc=00&cha=HHZ&starttime=2026-11-25T14:40:00&endtime=2026-11-25T15:20:00

`../../scripts/blast_time.py` reads it and writes `../blast_time.json`. N41A is the
nearest station that recorded in that period. The next two (N4 L40A, 139 km, and N4 P40B,
157 km) show nothing above their noise in those 40 minutes. The USGS earthquake catalog
lists no event within 400 km of the plant between 8:30 and 9:30 a.m. CST.

One station's vertical record gives a time and a rough distance, not a direction. So it
is likely, not shown, that the signal came from the plant.
