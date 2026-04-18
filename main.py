# %%

from pathlib import Path

from matplotlib import pyplot as plt
import geopandas as gpd
import pandas as pd
from pygeoops import centerline
import shapely

# %% setup

tracks_paths = [
    Path("/home/kai/Documents/gpx_archive/komoot/"),
    Path("/home/kai/Documents/gpx_archive/strava/")
]

for tracks_path in tracks_paths:
    assert tracks_path.is_dir()

countries_path = Path("data/ne_10m_admin_0_countries.zip")
assert countries_path.is_file()

provinces_path = Path("data/ne_10m_admin_1_states_provinces.zip")
assert provinces_path.is_file()

# %% load data

countries: gpd.GeoDataFrame = gpd.read_file(countries_path) \
    [["ADMIN", "ADM0_A3", "geometry"]] \
    .rename(columns={"ADMIN": "name", "ADM0_A3": "alpha_3"})  # type: ignore

provinces: gpd.GeoDataFrame = gpd.read_file(provinces_path) \
    [["name", "adm0_a3", "geometry"]] \
    .rename(columns={"adm0_a3": "alpha_3"})  # type: ignore

countries = countries.to_crs("EPSG:3857")
provinces = provinces.to_crs("EPSG:3857")

assert sum(provinces.merge(countries, on="alpha_3", how="left")["geometry_y"].isna()) == 0

# %% make regions

regions = provinces \
    .merge(countries[["alpha_3", "name"]], on="alpha_3", how="left") \
    .rename(columns={"name_x": "province", "name_y": "country"}) \
    [["province", "country", "geometry"]] \
    .dropna()

# %% load tracks

tracks_list = []

for tracks_path in tracks_paths:
    for track_path in tracks_path.glob("*.gpx"):
        tracks_list.append(gpd.read_file(track_path, layer="tracks").to_crs("EPSG:3857"))

tracks: gpd.GeoDataFrame = gpd.GeoDataFrame(pd.concat(tracks_list), crs="EPSG:3857")
assert list(set(t["geometry"].geom_type for _, t in tracks.iterrows())) == ["MultiLineString"]  # type: ignore

tracks = tracks[["name", "type", "geometry"]]  # type: ignore

print(f"loaded {len(tracks)} tracks")

# %%

regions_of_interest = [("Zürich", "Switzerland"), ("Valencia", "Spain"), ("Limburg", "Netherlands")]

# regions_of_interest = [("Valencia", "Spain")]
regions_of_interest = pd.DataFrame(regions_of_interest, columns=["province", "country"])
regions_of_interest = regions.merge(regions_of_interest, on=["province", "country"], how="inner")

tracks_of_interest: gpd.GeoDataFrame = tracks.sjoin(regions_of_interest, how="inner")  # type: ignore
tracks_of_interest = tracks_of_interest[["type", "province", "geometry"]].explode(index_parts=False)  # type: ignore
tracks_of_interest = tracks_of_interest.reset_index(drop=True).reset_index(names=["track_id"])  # type: ignore

# %%

provinces_list: list[str] = list(tracks_of_interest["province"].unique())

tracks_of_interest_clean = []

for province in provinces_list:
    print(f"simplifying {province}")

    current_tracks: gpd.GeoDataFrame \
        = tracks_of_interest[tracks_of_interest["province"] == province]  # type: ignore

    tracks_of_interest_clean.append({
        "province": province,
        "geometry": centerline(
            current_tracks["geometry"].buffer(30).union_all().simplify(10), densify_distance=10, min_branch_length=-2
        )
    })

tracks_of_interest_clean = gpd.GeoDataFrame(tracks_of_interest_clean, crs="EPSG:3857").explode(index_parts=False)

# %%

fig, ax = plt.subplots(1, len(provinces_list), figsize=(20 * len(provinces_list), 20))

for i, p in enumerate(provinces_list):
    current_tracks: gpd.GeoDataFrame \
        = tracks_of_interest_clean[tracks_of_interest_clean["province"] == p]  # type: ignore

    current_tracks.plot(ax=ax[i], color="black")

    # ax[i].set_xlim(current_tracks.total_bounds[0], current_tracks.total_bounds[2])
    # ax[i].set_ylim(current_tracks.total_bounds[1], current_tracks.total_bounds[3])
    ax[i].axis("off")

fig.tight_layout()
fig.show()

# %%

tracks_of_interest_clean.to_file("tracks_clean.gpkg")
