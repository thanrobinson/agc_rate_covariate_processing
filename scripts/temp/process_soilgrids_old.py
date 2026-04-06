import numpy as np
import rasterio as rio
import os
import glob
import subprocess

soils_folder = '/Users/kristine/WRI/MachineLearning/CarbonAI/SoilGrids'
out_folder = '/Users/kristine/WRI/MachineLearning/CarbonAI/SoilGrids/averaged'

os.chdir(soils_folder)
file_list = glob.glob('*.tif')


codes = np.unique([x[:-12] for x in file_list])
for code in codes:
    input_list = sorted(glob.glob(code+'*'))
    input_list = [os.path.join(soils_folder,x) for x in input_list]
    shape = None
    nodata = None
    profile = None
    with rio.open(input_list[0]) as src:
        nodata = src.nodata

    out_file = os.path.join(out_folder, '{}.tif'.format(code))
    #gdal_calc.py -A input.tif -B input2.tif --outfile=result.tif --calc="(A+B)/2"
    cmd = 'gdal_calc.py -A {} -B {} -C {} -D {} -E {} --overwrite --type=Float32 --outfile {} --co COMPRESS=LZW --NoDataValue={} --calc="(5.0*(A+B)+10.0*(B+C)+15*(C+D)+30*(D+E))/(2*60)"'.format(input_list[0],input_list[1],input_list[2],input_list[3],input_list[4],out_file,nodata)

    #print(cmd)
    # output = subprocess.check_output(cmd).decode('utf-8')
#     print(output)
    print(cmd)
    os.system(cmd)
#(5.0*(depth1+depth2)+10.0*(depth2+depth3)+15*(depth3+depth4)+30*(depth4+depth5))/(2*60)

