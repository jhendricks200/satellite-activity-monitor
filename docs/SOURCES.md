# Data, models and attribution

## Imagery

Contains modified Copernicus Sentinel data (2019–2026). The monthly
composites use Sentinel-2 L2A imagery from [Earth Search](https://earth-search.aws.element84.com/v1).
The [Copernicus legal notice](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice)
covers the source imagery. Each site summary in [out](../out/) records scene
identifiers. The project applies its own masks, composites and predictions.

## Reference data

* [USPVDB v4.0](https://energy.usgs.gov/uspvdb/), U.S. Geological Survey
  and Lawrence Berkeley National Laboratory. Selected array outlines are
  in [truth](../truth/). The [selection rule](M3_CONSTRUCTION_PROTOCOL.md)
  and [comparison protocol](M4_COMPARISON_PROTOCOL.md) define the samples.
* [WFIGS Interagency Fire Perimeters](https://data-nifc.opendata.arcgis.com/datasets/nifc::wfigs-interagency-fire-perimeters/about),
  National Interagency Fire Center. The original and repaired Eaton and
  Palisades geometries are stored together. The [repair script](../truth/repair_perimeter.py)
  explains the treatment of interior rings. These boundaries are proxies
  for burned area. Consult the source metadata for current terms.
* [Onera Satellite Change Detection](https://rcdaudt.github.io/oscd/),
  Daudt, Le Saux, Boulch and Gousseau, IGARSS 2018. The network in
  `models/network.pt` was trained on OSCD. Obtain the imagery and labels
  directly from the authors. The training archives are excluded.
* [Site descriptions](../sites.json) cite the reporting used for context.
  These sources do not supply pixel labels for the three monitored sites.

## Models and typefaces

IBM, NASA and Jülich publish the Prithvi-EO-2.0 TL model repositories under
Apache 2.0. See the [tiny](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-tiny-TL),
[100M](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-100M-TL)
and [300M](https://huggingface.co/ibm-nasa-geospatial/Prithvi-EO-2.0-300M-TL)
model cards. The loader fetches source and pretrained weights on demand.
This repository includes scores, predictions and training logs but excludes
those downloads and fine-tuned Prithvi weights.

The [font directory](../site/fonts/) includes the SIL Open Font License
notices for Archivo, Besley, IBM Plex and Newsreader. Upstream licenses
apply to their respective materials. The project's own code is released
under the [MIT License](../LICENSE).
