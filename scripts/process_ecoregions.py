import geopandas as gpd
import os
import pandas as pd
import numpy as np

#Forest Biomes:
# Tropical and subtropical moist broadleaf forests
# Tropical and subtropical dry broadleaf forests
# Tropical and subtropical coniferous forests
# Temperate broadleaf and mixed forests
# Temperate conifer forests
# Boreal forests or taiga
#
# These are the ones that we can include but will need to flag as separate somehow:
# Tropical and subtropical grasslands, savannas, and shrublands
# Temperate grasslands, savannas, and shrublands
# Mediterranean forests, woodlands, and scrub

# // //1. *******************************************************************
# // //EXPORTING BIOMES
# // //                                             BIOME_NAME  BIOME_NUM
# // // 1       Tropical & Subtropical Moist Broadleaf Forests        1.0
# // // 36        Tropical & Subtropical Dry Broadleaf Forests        2.0
# // // 71           Tropical & Subtropical Coniferous Forests        3.0
# // // 16                 Temperate Broadleaf & Mixed Forests        4.0
# // // 12                           Temperate Conifer Forests        5.0
# // // 10                                Boreal Forests/Taiga        6.0
# // // 28   Tropical & Subtropical Grasslands, Savannas & ...        7.0
# // // 5          Temperate Grasslands, Savannas & Shrublands        8.0
# // // 24                       Flooded Grasslands & Savannas        9.0
# // // 18                     Montane Grasslands & Shrublands       10.0
# // // 0                                               Tundra       11.0
# // // 205                                                N/A       11.0
# // // 2             Mediterranean Forests, Woodlands & Scrub       12.0
# // // 3                           Deserts & Xeric Shrublands       13.0
# // // 22                                           Mangroves       14.0

target_biome_numbers = [1,2,3,4,5,6,7,8,12]

ecoregions_file = '/Users/kristine/WRI/MachineLearning/CarbonAI/Ecoregions2017/Ecoregions2017.shp'
ecoregions = gpd.read_file(ecoregions_file)
print(list(ecoregions))

ecoregions_removed = ecoregions[ecoregions['BIOME_NUM'].isin(target_biome_numbers)]

out_file = '/Users/kristine/WRI/MachineLearning/CarbonAI/EcoregionsSusanBiomesOnly.shp'
ecoregions_removed.to_file(out_file)