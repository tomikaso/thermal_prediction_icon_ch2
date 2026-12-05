import numpy as np
import locations
import json
import thermal_model_ch2
import datetime as dt

fc_day = 0
start_time = dt.datetime.now()
init = start_time.strftime("%Y%m%d")
# init = "20261121"
system_path = '/home/meteoman/icon_ch2/'
# system_path = ''
path = system_path + "data/"
file_location = system_path + "emagrams/"
with open(system_path + "load_status.json", "r") as file:
    load_status = json.load(file)
print(f"Last Leadtime: {load_status["leadtime"]}, model run: z{load_status["model_run"]}")
model_run = f'ICON-CH2, run: {init} z{load_status["model_run"]}'

temperature = np.load(f'{path}temperature_icon_ch2_{init}.npy')
altitude = np.load(f'{path}altitude_icon_ch2_{init}.npy')
dewpoint = np.load(f'{path}dewpoint_icon_ch2_{init}.npy')
wind_speed = np.load(f'{path}wind_speed_icon_ch2_{init}.npy')
wind_direction = np.load(f'{path}wind_direction_icon_ch2_{init}.npy')
radiation = np.load(f'{path}radiation_icon_ch2_{init}.npy')
cloudcover = np.load(f'{path}cloudcover_icon_ch2_{init}.npy')
percipitation = np.load(f'{path}percipitation_icon_ch2_{init}.npy')
pressure = np.load(f'{path}pressure_icon_ch2_{init}.npy')

# wind-direction
def wind_dir_str(grad):
    wd = ['N', 'NO', 'O', 'SO', 'S', 'SW', 'W', 'NW', 'N']
    return wd[int(0.5 + grad / 45)]

def wind_string(grad):
    wd = ['Nordwind', 'NO-Wind', 'Ostwind', 'SO-Wind', 'Südwind', 'SW-Wind', 'Westwind', 'NW-Wind', 'Nordwind']
    return wd[int(0.5 + grad / 45)]


# preparing a dictionary for thermal data and wind
def add_thermal(data_dict, height, thermals, clouds, wind, wind_deg):
    model_data = {
        "thermals":thermals,
        "clouds": clouds,
        "wind": wind,
        "wind_deg": wind_deg
        }
    data_dict.setdefault(height, model_data)
model_datas = {}

# preparing the JSON
def add_entry(data_dict, day, location, hour, sun, cloudcover, lift, base, wind, wind_deg, pfd, freezing_level, soar, model_datas):
    # ensure integers
    day = int(day)
    location = int(location)
    hour = int(hour)

    # create a Dictionary from the parameters
    parameters = {
        "sun": str(sun),
        "cloudcover": str(cloudcover),
        "lift": str(lift),
        "base": str(base),
        "wind": str(wind),
        "wind_deg": wind_deg,
        "potential": int(pfd),
        "freezing": freezing_level,
        "soar": soar,
        "model_data": model_datas,
    }

    # Add another set
    data_dict.setdefault(day, {}).setdefault(location, {})[hour] = parameters

# 1. Start with an empty dictionary
thermal_data = {}
location_totals = {}

loc = 0
level = 80

while fc_day < 5:    
    while loc < locations.max_locations:
    
        print(f"Day {fc_day}: Location {loc}: {locations.name_start[loc]}")
        total_distance, soar_pot = 0, 0
        wind_max, foehn, bise, bise_start, light_bise_start = 0, 0, 0, 0, 0
        high_altitude_wind_max, high_altitude_wind_dir = 0, 0
        extra_text = ""
        l_time = 9 + fc_day * 24
        while l_time <= 20 + fc_day * 24:

            strong_wind = 0
            freezing_level = 400
            # here we start. We are in which level?
            level = 38
            while altitude[loc, level, l_time] > locations.start_height[loc]:
                level += 1
            temp_start = temperature[loc, level, l_time]
            wind_start = int(wind_speed[loc, level, l_time])
            wind_dir_start = wind_direction[loc, level, l_time]
            wind_top = int(wind_speed[loc, level-5, l_time])
            wind_high = int(wind_speed[loc, level-10, l_time])
            wind_dir_high = wind_direction[loc-10, level, l_time]

            # calculate the cloudcover
            sun = round(radiation[loc,l_time]/800 * 100) # radiation in % of possible maximum
            cch = int (cloudcover[loc,l_time] / 100)
            ccm = int ((cloudcover[loc,l_time] % 100) / 10)
            ccl = int ((cloudcover[loc,l_time] % 10) / 1)
            cc = f'{ccl}-{ccm}-{cch}'

            # calculate pressure difference: Locarno TI - Wald ZH
            north_south_diff = pressure[1, l_time] - pressure[0, l_time]

            # here comes the call of the thermal model
            model_result, best_lift, base = thermal_model_ch2.calculate_thermals(loc, l_time, l_time % 24)
            # calculate the PFD
            distance = 0
            if best_lift >= 1:  # root-function gets 1 with a base of 2'000 meters
                distance = int(distance + 4 * best_lift * locations.xc_potential[loc]
                            * pow(max((base - locations.flight_range_low[loc]), 0), 0.5) / 28.2)
            elif best_lift > 0.5:
                distance = distance + 1
            total_distance += distance

            # lift
            if wind_start <= locations.wind_limit_start[loc] and wind_top <= locations.wind_limit_top[loc]:
                lift = best_lift
                content_lift = str(lift)
            else:
                lift, distance = 0, 0
                content_lift = "Wind"
            if locations.south_foehn_tolerance[loc] < north_south_diff or \
                    north_south_diff < locations.north_wind_tolerance[loc]:
                lift, distance = 0, 0
                content_lift = str(lift)
            
            # strong wind
            if wind_start > 65:
                strong_wind = strong_wind + 100
            if wind_start > 40:
                strong_wind = strong_wind + 10
            elif wind_start > 25:
                strong_wind = strong_wind + 1
            # bise
            if (wind_dir_start < 120 or wind_dir_start > 340) and wind_start > 25:
                bise = bise + 100
            elif (wind_dir_start < 120 or wind_dir_start > 340) and wind_start > 15:
                bise = bise + 10
                if bise_start == 0 and light_bise_start == 0:  # bise by change of wind-direction
                    bise_start = l_time % 24
            elif (wind_dir_start < 120 or wind_dir_start > 340) and wind_start > 5:
                bise = bise + 1
                if light_bise_start == 0:
                    light_bise_start = l_time % 24
            if wind_start > wind_max:  # determine direction of the wind-max
                wind_max = wind_start
                major_wind_dir = wind_dir_start
            # base
            base_height = int(round((base / 50)) * 50)
            if locations.south_foehn_tolerance[loc] < north_south_diff or \
                    north_south_diff < locations.north_wind_tolerance[loc]:
                if north_south_diff > 0:
                    foehn = max(foehn, north_south_diff)
                else:
                    foehn = min(foehn, north_south_diff)
                content_base = str(int(north_south_diff + 0.5)) + "hPa"
                lift, distance = 0, 0
            elif percipitation[loc, l_time] > 0.1 and temp_start >= 1:
                content_base = 'Regen'
            elif percipitation[loc, l_time] > 0.1 and temp_start < 1:
                content_base = 'Schnee'
            else:
                if lift > 0:
                    content_base = str(base_height)
                else:
                    content_base = "-"

            # high altitude wind
            if wind_high > high_altitude_wind_max and 10 < l_time <= 16:
                high_altitude_wind_max = wind_high
                high_altitude_wind_dir = wind_dir_high

            # getting the freezing level height
            lv = 79 # beginning almost at ground level
            while lv > 20 and temperature[loc, lv, l_time] > 0:
                lv = lv - 1
            if (temperature[loc, lv + 1, l_time] - temperature[loc, lv, l_time]) != 0: # where exactly is the freezing level
                delta_t_fac = temperature[loc, lv, l_time] / (temperature[loc, lv + 1, l_time] - temperature[loc, lv, l_time])
            else: 
                delta_t_fac = 1
            freezing_level = int(delta_t_fac * altitude[loc, lv, l_time] + (1- delta_t_fac) * altitude[loc, lv + 1, l_time])

            # soaring - only for alp Scheidegg
            soaring_current = 0
            if loc == 0:
                if (210 < wind_dir_start <= 300) and foehn < 4.5 and (15 < wind_start <= 35) and \
                        wind_top < 50 \
                        and (percipitation[loc, l_time] + percipitation[loc, l_time + 1] < 0.2):
                    if soar_pot == 0: # Groundhandling
                        soar_pot, soaring_current = 1, 1
                    if wind_start > 20: # Soaring green
                        soaring_current = 2
                        if soar_pot < 2:
                            soar_pot = 2
                    if wind_start > 25: # Soaring orange
                        soaring_current, soar_pot = 3, 3

                # write to the JSON
            add_entry(thermal_data, fc_day, loc, l_time % 24, sun, cc,     
                lift=str(content_lift),
                base=str(content_base),
                wind=str(wind_start),
                wind_deg=round(wind_dir_start),
                pfd = distance,
                freezing_level=freezing_level,
                soar = soaring_current,
                model_datas=model_result,
            )
            l_time += 1
        # creation of comments
        if bise > 1:
            extra_text = "Bisentendenz"
            if light_bise_start >= 12:
                extra_text = "Bisentendenz ab " + str(int(light_bise_start)) + "Uhr"
        if strong_wind > 3:
            extra_text = "mässiger " + wind_string(major_wind_dir)
        if bise > 25:
            extra_text = "Bise"
            if bise_start >= 12:
                extra_text = "Bise ab " + str(int(bise_start)) + "Uhr"
        if abs(foehn) > 4:
            extra_text = "Druckdifferenz " + str(int(foehn + 0.5)) + "hPa!"
        if bise > 250:
            extra_text = "zügige Bise"
        if strong_wind > 50:
            extra_text = "kräftiger " + wind_string(major_wind_dir)
        if abs(foehn) > 6:
            extra_text = "Druckdifferenz " + str(int(foehn + 0.5)) + "hPa!"
        if strong_wind > 150:
            extra_text = "stürmischer " + wind_string(major_wind_dir)
        if extra_text == '':
            bindung = ''
        else:
            bindung = '- '

        # create comment-text, line 3
        comment_text = ''
        if strong_wind < 51:  # altitude wind comment in case the wind is below "kräftig"
            wd = wind_dir_str(wind_dir_high)
            if high_altitude_wind_max > 25:
                comment_text = 'mässiger ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
            if high_altitude_wind_max > 40:
                comment_text = 'kräftiger ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
            if high_altitude_wind_max > 60:
                comment_text = 'starker ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
        # add location summaries
        location_totals = {
            "potential": total_distance,
            "comment": extra_text,
            "comment2": comment_text,
            "soar_pot": soar_pot,
            "modelrun": model_run,
        }
        thermal_data.setdefault(fc_day, {}).setdefault(loc, {})[24] = location_totals # position 24 in JSON
        loc += 1
    loc = 0
    fc_day +=1
# save the .json :-)
with open(f"{file_location}thermal_forecast.json", "w", encoding="utf-8") as f:
    json.dump(thermal_data, f, indent=4, ensure_ascii=False)

print("JSON sucessfully exported!")
