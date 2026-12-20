/**
 * Monthly NDVI per district for Pakistan - MODIS MOD13Q1 (250 m, 16-day), cropland pixels only.
 * HOW TO RUN: open https://code.earthengine.google.com (free Google Earth Engine account, "non-commercial/research" project),
 * paste this whole file, press Run, then open the Tasks tab and press RUN on the export. A CSV appears in your Google Drive.
 * Rename it to 03b_ndvi_monthly.csv and put it in pk/data/processed/.
 *
 * What it does, per district centre point:
 *   1. takes a circle of RADIUS_KM around the district centre (we have centre points, not district polygons)
 *   2. keeps only 250 m pixels whose centre falls on cropland according to ESA WorldCover 2021 (class 40)
 *   3. drops poor-quality MODIS pixels (SummaryQA > 1: cloudy / snow / unreliable)
 *   4. averages NDVI of the 16-day composites that start in each month
 * Limits: a circle is NOT the district (big districts are only sampled near the centre); NDVI is for ALL crops in the circle, not one crop.
 */
var RADIUS_KM = 15;
var START = '2022-01-01', END = '2025-04-01';   // END is exclusive
var points = ee.FeatureCollection([
  ee.Feature(ee.Geometry.Point([65.4648, 26.424]), {district: "Awaran", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([69.6912, 29.9845]), {district: "Barkhan", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.6587, 29.3407]), {district: "Bolan", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([63.418, 28.875]), {district: "Chagai", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([69.0112, 29.0596]), {district: "Dera Bughti", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([62.5475, 25.4253]), {district: "Gwadar", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.0864, 30.0416]), {district: "Harnai", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.1027, 28.249]), {district: "Jaffarabad", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.5426, 28.3699]), {district: "Jhal Magsi", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.6587, 29.3407]), {district: "Kachhi", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([66.7699, 29.0885]), {district: "Kalat", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([65.4967, 28.7293]), {district: "Kharan", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([66.4813, 27.2938]), {district: "Khuzdar", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.0242, 31.1163]), {district: "Killa Abdullah", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.4993, 31.0534]), {district: "Killa Saifullah", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.8072, 29.6441]), {district: "Kohlu", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([66.6034, 25.7734]), {district: "Lasbela", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.88, 30.4779]), {district: "Loralai", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([66.7305, 29.7456]), {district: "Mastung", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([69.958, 30.8971]), {district: "Musakhel", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.1292, 28.6264]), {district: "Nasirabad", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([65.7325, 29.4468]), {district: "Nushki", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([64.2021, 26.7147]), {district: "Panjgur", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.1308, 30.703]), {district: "Pishin", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([67.0774, 30.1414]), {district: "Quetta", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([69.7636, 31.6809]), {district: "Sherani", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.2508, 29.7277]), {district: "Sibi", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([63.0918, 26.0079]), {district: "Turbat", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([64.3076, 27.7921]), {district: "Washuk", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([69.1969, 31.2118]), {district: "Zhob", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([68.0657, 30.3807]), {district: "Ziarat", province: "Balochistan"}),
  ee.Feature(ee.Geometry.Point([73.2911, 34.0946]), {district: "Abbottabad", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.4857, 34.7458]), {district: "Bajaur", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.6553, 32.985]), {district: "Bannu", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([73.1374, 34.7618]), {district: "Battagram", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.5563, 34.4307]), {district: "Buner", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.6994, 34.2479]), {district: "Charsadda", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.0476, 36.0877]), {district: "Chitral", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.625, 31.85]), {district: "Dera Ismail Khan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.8202, 34.8409]), {district: "Dir Lower", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.0482, 35.3105]), {district: "Dir Upper", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.8042, 33.4122]), {district: "Hangu", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.8756, 34.0478]), {district: "Haripur", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.1106, 33.1013]), {district: "Karak", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.2054, 34.04]), {district: "Khyber", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.4882, 33.4122]), {district: "Kohat", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([73.1065, 35.2133]), {district: "Kohistan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.3844, 33.6896]), {district: "Kurram", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.8797, 32.5703]), {district: "Lakki Marwat", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.8236, 34.5166]), {district: "Malakand", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([73.5119, 34.6957]), {district: "Mansehra", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.0808, 34.3034]), {district: "Mardan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.3665, 34.4461]), {district: "Mohmand", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([69.9428, 32.9571]), {district: "North Waziristan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.0028, 33.9171]), {district: "Nowshera", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.8782, 33.6949]), {district: "Orakzai", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.6, 33.9417]), {district: "Peshawar", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.7899, 34.8467]), {district: "Shangla", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([69.6775, 32.2915]), {district: "South Waziristan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.6553, 32.985]), {district: "Sub-Division Bannu", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.625, 31.85]), {district: "Sub-Division D.I. Khan", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([71.4882, 33.4122]), {district: "Sub-Division Kohat", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.4768, 34.1412]), {district: "Swabi", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.5118, 35.2331]), {district: "Swat", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([70.3738, 32.3187]), {district: "Tank", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.876, 34.5586]), {district: "Torghar", province: "Khyber Pakhtunkhwa"}),
  ee.Feature(ee.Geometry.Point([72.4251, 33.5034]), {district: "Attock", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.9974, 29.5772]), {district: "Bahawalnagar", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.7667, 28.8304]), {district: "Bahawalpur", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.3379, 31.6811]), {district: "Bhakkar", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.5332, 32.8737]), {district: "Chakwal", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.7924, 31.6698]), {district: "Chiniot", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([70.4101, 30.4803]), {district: "Dera Ghazi Khan", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.1976, 31.2311]), {district: "Faisalabad", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.0537, 32.1884]), {district: "Gujranwala", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.0379, 32.718]), {district: "Gujrat", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.543, 32.0511]), {district: "Hafizabad", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.958, 33.6509]), {district: "Islamabad", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.1417, 31.1719]), {district: "Jhang", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.3728, 32.8362]), {district: "Jhelum", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.14, 31.0029]), {district: "Kasur", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.0651, 30.3157]), {district: "Khanewal", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.0528, 32.1249]), {district: "Khushab", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.0128, 29.8924]), {district: "Kot Addu", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.4053, 31.4863]), {district: "Lahore", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.284, 30.9972]), {district: "Layyah", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.7446, 29.6712]), {district: "Lodhran", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.4708, 32.4348]), {district: "Mandi Bahauddin", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.5148, 32.7043]), {district: "Mianwali", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.3656, 29.9259]), {district: "Multan", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.4381, 33.5413]), {district: "Murree", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([71.0128, 29.8924]), {district: "Muzaffargarh", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.8497, 31.4322]), {district: "Nankana Sahib", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([75.0434, 32.2058]), {district: "Narowal", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.7334, 30.6971]), {district: "Okara", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.307, 30.2886]), {district: "Pakpattan", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([70.4605, 28.4854]), {district: "Rahim Yar Khan", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([70.1529, 29.1455]), {district: "Rajanpur", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.4381, 33.5413]), {district: "Rawalpindi", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.8961, 30.5501]), {district: "Sahiwal", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.7893, 32.0688]), {district: "Sargodha", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([73.9854, 31.714]), {district: "Sheikhupura", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.5683, 32.4421]), {district: "Sialkot", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.5332, 32.8737]), {district: "Talagang", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.5369, 30.9286]), {district: "Toba Tek Singh", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([72.3188, 29.9828]), {district: "Vehari", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([74.0537, 32.1884]), {district: "Wazirabad", province: "Punjab"}),
  ee.Feature(ee.Geometry.Point([68.8011, 24.7519]), {district: "Badin", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([67.5052, 26.7676]), {district: "Dadu", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.6838, 27.8658]), {district: "Ghotki", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.4444, 25.355]), {district: "Hyderabad", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.5143, 28.1764]), {district: "Jacobabad", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([67.8522, 25.7859]), {district: "Jamshoro", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([67.6832, 27.6466]), {district: "Kambar Shahdadkot", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([67.0633, 24.9666]), {district: "Karachi", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.1674, 28.2364]), {district: "Kashmore", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.9411, 26.9596]), {district: "Khairpur", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.2021, 27.5308]), {district: "Larkana", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.4217, 25.7708]), {district: "Matiari", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.1597, 25.307]), {district: "Mirpurkhas", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.0981, 26.8884]), {district: "Naushahro Feroze", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.2912, 25.9792]), {district: "Sanghar", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.2845, 26.3094]), {district: "Shaheed Benazirabad", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.5721, 27.9221]), {district: "Shikarpur", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.0654, 27.5453]), {district: "Sukkur", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.7527, 25.4805]), {district: "Tando Allahyar", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([68.4601, 25.0247]), {district: "Tando Muhammad Khan", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([70.241, 24.9431]), {district: "Tharparkar", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([67.709, 24.6942]), {district: "Thatta", province: "Sindh"}),
  ee.Feature(ee.Geometry.Point([69.8114, 25.3327]), {district: "Umarkot", province: "Sindh"})
]);
var areas = points.map(function(f) { return f.buffer(RADIUS_KM * 1000); });

var modis = ee.ImageCollection('MODIS/061/MOD13Q1').filterDate(START, END).select(['NDVI', 'SummaryQA']);
var proj = modis.first().select('NDVI').projection();
// cropland mask at 10 m (ESA WorldCover class 40). Earth Engine samples it at the 250 m output grid, so no reprojection is needed.
var cropMask = ee.Image('ESA/WorldCover/v200/2021').select('Map').eq(40);

var months = ee.List.sequence(0, ee.Date(END).difference(ee.Date(START), 'month').subtract(1));
var rows = ee.FeatureCollection(months.map(function(i) {
  var d0 = ee.Date(START).advance(i, 'month'), d1 = d0.advance(1, 'month');
  var img = modis.filterDate(d0, d1)
    .map(function(im) { return im.select('NDVI').updateMask(im.select('SummaryQA').lte(1)).multiply(0.0001); })
    .mean().updateMask(cropMask).rename('ndvi');
  return img.reduceRegions({
    collection: areas, reducer: ee.Reducer.mean().combine(ee.Reducer.max(), '', true).combine(ee.Reducer.count(), '', true),
    scale: 250, crs: proj
  }).map(function(f) { return f.set('month', d0.format('YYYY-MM')); });
})).flatten();

// GEE names the output columns differently depending on the band count, so look for the usual names
function pick(f, names) {
  var r = ee.List([null]);
  names.forEach(function(n) { r = ee.Algorithms.If(f.propertyNames().contains(n), ee.List([f.get(n)]), r); });
  return ee.List(r).get(0);
}
// keep only the columns we need
var out = rows.map(function(f) {
  return ee.Feature(null, {district: f.get('district'), province: f.get('province'), month: f.get('month'),
    ndvi_mean: pick(f, ['ndvi_mean', 'mean', 'ndvi']), ndvi_max_pixel: pick(f, ['ndvi_max', 'max']), cropland_pixels: pick(f, ['ndvi_count', 'count'])});
});
print('rows', out.size());
Export.table.toDrive({collection: out, description: 'ndvi_monthly_pakistan', fileNamePrefix: 'ndvi_monthly_pakistan', fileFormat: 'CSV',
  selectors: ['district', 'province', 'month', 'ndvi_mean', 'ndvi_max_pixel', 'cropland_pixels']});
