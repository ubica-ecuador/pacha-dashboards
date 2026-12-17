-- One row per ride of the Hitchhiking Rides Dataset (Hitchwiki data standard). A ride's stops are a
-- JSON list: the first is where the hitchhiker stood (its location always exact, with how long they
-- waited, ISO 8601 "PT<n>M", and sometimes when the car left); the last, when there are two or
-- more, is where the ride ended, often only a direction (is_exact false on hitchmap.com).
INSTALL spatial;
LOAD spatial;
-- Points are (longitude, latitude), for ST_Distance_Sphere too.
SET geometry_always_xy = true;

CREATE TABLE countries AS
SELECT ADMIN AS country, CONTINENT AS continent, geom
FROM ST_Read('countries.geojson');

CREATE TABLE raw AS
SELECT *,
  json_extract(stops, '$[0]') AS s0,
  CASE WHEN json_array_length(stops) >= 2 THEN json_extract(stops, '$[#-1]') END AS s1
FROM 'source.parquet';

CREATE TABLE rides AS
SELECT
  json_extract_string(s0, '$.location.latitude')::DOUBLE AS latitude,
  json_extract_string(s0, '$.location.longitude')::DOUBLE AS longitude,
  -- When the ride left if they said so, else when it was logged (the old sites kept only that).
  try_cast(json_extract_string(s0, '$.departure_time') AS TIMESTAMP) AS departed,
  try_cast(submission_time AS TIMESTAMP) AS logged,
  -- Waits over a day are typing slips (the longest says 100,000 minutes): left out, not capped.
  nullif(least(try_cast(regexp_extract(json_extract_string(s0, '$.waiting_duration'), '^PT(\d+)M$', 1) AS INTEGER), 1441), 1441) AS wait_min,
  rating::INTEGER AS rating,
  CASE
    WHEN signals IS NULL THEN 'not said'
    WHEN len(list_distinct(json_extract_string(signals, '$[*].methods[*]'))) > 1 THEN 'several'
    ELSE coalesce(json_extract_string(signals, '$[*].methods[*]')[1], 'not said')
  END AS method,
  no_ride IS NOT NULL AS gave_up,
  json_extract_string(s1, '$.location.latitude')::DOUBLE AS lat1,
  json_extract_string(s1, '$.location.longitude')::DOUBLE AS lng1,
  json_extract_string(s1, '$.location.is_exact') = 'true' AS dest_exact,
  source,
  nullif(trim(regexp_replace(comment, '\s+', ' ', 'g')), '') AS comment
FROM raw;

-- The country a spot stands in; a spot on a coast that Natural Earth's 1:50m outline leaves in the
-- sea takes the nearest country within half a degree (about 50 km).
CREATE TABLE spots AS SELECT DISTINCT latitude, longitude FROM rides;
CREATE TABLE spot_country AS
SELECT s.latitude, s.longitude, c.country, c.continent
FROM spots s JOIN countries c ON ST_Within(ST_Point(s.longitude, s.latitude), c.geom);
INSERT INTO spot_country
SELECT latitude, longitude, arg_min(country, d), arg_min(continent, d)
FROM (
  SELECT s.latitude, s.longitude, c.country, c.continent, ST_Distance(ST_Point(s.longitude, s.latitude), c.geom) AS d
  FROM spots s ANTI JOIN spot_country k USING (latitude, longitude)
  JOIN countries c ON ST_DWithin(ST_Point(s.longitude, s.latitude), c.geom, 0.5)
)
GROUP BY latitude, longitude;

COPY (
  SELECT
    row_number() OVER (ORDER BY coalesce(r.departed, r.logged), r.latitude, r.longitude)::INTEGER AS id,
    -- The sites start in 2005: the handful of earlier dates (1986, 1990...) are typing slips, left undated.
    CASE WHEN coalesce(r.departed, r.logged) >= TIMESTAMP '2005-01-01' THEN coalesce(r.departed, r.logged) END AS time,
    r.departed IS NOT NULL AND r.departed >= TIMESTAMP '2005-01-01' AS time_is_departure,
    r.latitude, r.longitude,
    r.wait_min, r.rating, r.method, r.gave_up,
    r.lat1, r.lng1, r.dest_exact,
    CASE WHEN r.lat1 IS NOT NULL THEN round(ST_Distance_Sphere(ST_Point(r.longitude, r.latitude), ST_Point(r.lng1, r.lat1)) / 1000, 1) END AS ride_km,
    coalesce(c.country, 'At sea or unmapped') AS country,
    coalesce(c.continent, 'Unmapped') AS continent,
    r.source,
    CASE WHEN length(r.comment) > 400 THEN left(r.comment, 399) || '…' ELSE r.comment END AS comment
  FROM rides r
  LEFT JOIN spot_country c ON c.latitude = r.latitude AND c.longitude = r.longitude
  WHERE r.latitude BETWEEN -90 AND 90 AND r.longitude BETWEEN -180 AND 180
  ORDER BY id
) TO 'rides.parquet' (FORMAT parquet, COMPRESSION zstd);

SELECT count(*) AS rides, min(time) AS first, max(time) AS last,
       count(wait_min) AS with_wait, median(wait_min) AS median_wait,
       count(lat1) AS with_destination, count(*) FILTER (WHERE country = 'At sea or unmapped') AS unmapped,
       median(ride_km) AS median_km, max(ride_km) AS max_km
FROM 'rides.parquet';
