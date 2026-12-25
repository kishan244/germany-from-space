# Third-party work

## S2TD, the lorry detection method

`gfs/s2td.py` is a port of https://github.com/hfisser/S2TD, and the trained model is downloaded from
that repository. Paper: Fisser H, Khorsandi E, Wegmann M, Baier F. Detecting Moving Trucks on Roads
Using Sentinel-2 Data. Remote Sensing. 2022; 14(7):1595. https://doi.org/10.3390/rs14071595

The MIT License (MIT)
Copyright (c) 2021 Henrik Fisser

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE
OR OTHER DEALINGS IN THE SOFTWARE.

## Data

- Contains modified Copernicus Sentinel data 2019-2026, read through Earth Search.
- Motorway lines: (c) OpenStreetMap contributors, ODbL.
- Truck toll index: Statistisches Bundesamt (Destatis), dl-de/by-2-0.
- Crude steel: Wirtschaftsvereinigung Stahl, monthly releases and yearly revisions.
