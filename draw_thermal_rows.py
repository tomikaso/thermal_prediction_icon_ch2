import numpy as np
import locations
import json
import thermal_model_ch2
import datetime as dt
import math
from thermal_low import thermal_low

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

# generate the pressure-difference Locarno (position 1) to Scheidegg (position 0)
pos = 0
north_south_diff = []
while pos < 5 * 24:
    north_south_diff.append(pressure[1, pos] - pressure[0, pos])
    pos = pos + 1

###########################################
# detect cold-fronts in the pressure-diff
###########################################
wds = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Heute']
t = 1
cold_fronts = []
max_p = 0
min_p = 0
front_begin = 0
front_end = 0
front_event = ""
while t < 24 * 5 - 12:
    if north_south_diff[t] > max(north_south_diff[t + 1: t + 5]) and north_south_diff[t] > -3:  # local max detected
        max_p = north_south_diff[t]
        min_p = north_south_diff[t]
        front_begin = t
        q = 1
        while q <= 16 and t + q < 24 * 5:
            if north_south_diff[t + q] < min_p:
                min_p = north_south_diff[t + q]
                front_end = min(t + q, 24 * 5)
            q = q + 1
        if max_p - min_p > 5:
            front_event = "Front"
            front_color = (255, 165, 0)  # orange
            t = front_end
            if max_p - min_p > 9:
                front_event = "markante\nKaltfront"
                front_color = (255, 0, 0)  # red
            cold_fronts.append({"event": front_event, "front_begin": front_begin, "front_end": front_end,
                                "front_color": front_color})
    t = t + 1
print('coldfronts: ', cold_fronts)

loc = 0
level = 80

while fc_day < 5:    
    while loc < locations.max_locations:
        total_distance, soar_pot = 0, 0
        wind_max, foehn, bise, bise_start, light_bise_start = 0, 0, 0, 0, 0
        high_altitude_wind_max, high_altitude_wind_dir = 0, 0
        extra_text = ""
        l_time = 9 + fc_day * 24
        strong_wind = 0
        while l_time <= 20 + fc_day * 24:
            freezing_level = 400
            # here we start. We are in which level?
            level = 38
            while altitude[loc, level, l_time] > locations.start_height[loc]:
                level += 1
            temp_start = temperature[loc, level, l_time]
            wind_start = int(wind_speed[loc, level, l_time])
            wind_dir_start = wind_direction[loc, level, l_time]
            wind_top = int(wind_speed[loc, level-7, l_time])
            wind_high = int(wind_speed[loc, level-14, l_time])
            wind_dir_high = wind_direction[loc-14, level, l_time]

            # calculate the cloudcover
            sun = round(radiation[loc,l_time]/800 * 100) # radiation in % of possible maximum
            cch = int (cloudcover[loc,l_time] / 100)
            ccm = int ((cloudcover[loc,l_time] % 100) / 10)
            ccl = int ((cloudcover[loc,l_time] % 10) / 1)
            cc = f'{ccl}-{ccm}-{cch}'

            # calculate pressure difference: Locarno TI - Wald ZH
            north_south_diff2 = pressure[1, l_time] - pressure[0, l_time]

            # here comes the call of the thermal model
            model_result, best_lift, base = thermal_model_ch2.calculate_thermals(loc, l_time, l_time % 24)
            # calculate the PFD
            distance = 0
            if best_lift >= 1:  # root-function gets 1 with a base of 2'000 meters
                distance = int(distance + 4 * best_lift * locations.xc_potential[loc]
                            * pow(max((base - locations.flight_range_low[loc]), 0), 0.5) / 28.2)
            elif best_lift > 0.5:
                distance = distance + 1

            # lift
            if wind_start <= locations.wind_limit_start[loc] and wind_top <= locations.wind_limit_top[loc]:
                lift = best_lift
                content_lift = str(lift)
            else:
                lift, distance = 0, 0
                content_lift = "Wind"
            if locations.south_foehn_tolerance[loc] < north_south_diff2 or \
                    north_south_diff2 < locations.north_wind_tolerance[loc]:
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
            if locations.south_foehn_tolerance[loc] < north_south_diff2 or \
                    north_south_diff2 < locations.north_wind_tolerance[loc]:
                if north_south_diff2 > 0:
                    foehn = max(foehn, north_south_diff2)
                else:
                    foehn = min(foehn, north_south_diff2)
                content_base = str(int(north_south_diff2 + 0.5)) + "hPa"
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
                    
            # increase total_distance
            total_distance += distance
            # high altitude wind
            if wind_high > high_altitude_wind_max and 10 < l_time % 24 <= 16:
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
            wd = wind_dir_str(high_altitude_wind_dir)
            if high_altitude_wind_max > 25:
                comment_text = 'mässiger ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
            if high_altitude_wind_max > 40:
                comment_text = 'kräftiger ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
            if high_altitude_wind_max > 60:
                comment_text = 'starker ' + wd + '-Höhenwind: ' + str(round(high_altitude_wind_max / 5) * 5) + 'km/h.'
        cfr = 0  # highlight cold front
        while cfr < len(cold_fronts):
            if fc_day * 24 + 5 < cold_fronts[cfr].get("front_begin") < fc_day * 24 + 16:
                comment_text = 'Vorsicht: Front!'
                print ("Front commented: ", fc_day)
            cfr = cfr + 1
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

################################
# create pressure_diff-diagram
################################
w, h, border  = 1140, 680, 60
padding = 8
now = dt.datetime.now()
d = 0
SVG = f'<svg width="{w}" height="{h}" style="background-color:arcticblue" xmlns="http://www.w3.org/2000/svg">'
SVG += f'<rect width="{w}" height="{h}" x="{0}" y="{0}" fill="azure" stroke="darkred" />'
weekday = int(now.strftime("%w"))
wday = 7
while d < 5:  # create days and lines
    x0, y0, x1, y1 = border + d * 204, border, border + (d + 1) * 204, h - border
    fill=(215, 244 - 20 * (d % 2), 255 - 20 * (d % 2))
    SVG += f'<rect width="{x1-x0}" height="{y1-y0}" x="{x0}" y="{y0}" fill="rgb{fill}" stroke="darkred" />'
    
    x, y , text = border + d * 204 + padding, h - border / 2, wds[wday]
    SVG += f'<text x="{x}" y="{y}" fill="grey" font-family="sans-serif" font-size="16">{text}</text>'
    
    d = d + 1
    wday = (weekday + d) % 7

cf = 0  # highlight cold front
while cf < len(cold_fronts):
    f_col = cold_fronts[cf].get("front_color")
    x0, y0, x1, y1 = border + 8.5 * cold_fronts[cf].get("front_begin"), border, border + 8.5 * min(cold_fronts[cf].get("front_end"), 5 * 24), h - border
    fill=f_col
    SVG += f'<rect width="{x1-x0}" height="{y1-y0}" x="{x0}" y="{y0}" fill="rgb{fill}" stroke="darkred" />'

    if math.floor(cold_fronts[cf].get("front_begin") / 24) != \
            math.floor(min(cold_fronts[cf].get("front_end"), 5 * 24) / 24):  # split the box at the daybreak
        x0, y0, x1, y1 = border + 8.5 * math.floor(min(cold_fronts[cf].get("front_end"), 5 * 24) / 24) * 24, border, border + 8.5 * min(cold_fronts[cf].get("front_end"), 5 * 24), h - border

        fill=(f_col[0] - 20, f_col[1], f_col[2])

        SVG += f'<rect width="{x1-x0}" height="{y1-y0}" x="{x0}" y="{y0}" fill="rgb{fill}" stroke="darkred" />'
    x, y , text = border + 8.5 * cold_fronts[cf].get("front_begin") + padding,border + 20, cold_fronts[cf].get("event")
    SVG += f'<text x="{x}" y="{y}" fill="grey" font-family="sans-serif" font-size="16">{text}</text>'
    
    cf = cf + 1

s = - 12
while s <= 12:  # y-lines
    x0, y0, x1, y1 = border, (h / 2) - 20 * s, w - border, (h / 2) - 20 * s
    thickness = 1
    if s == 0:
        thickness = 3
    SVG += f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="red" stroke-width="{thickness}"/>'
    x, y, text = border - 30, (h / 2) - 20 * s, str(s)
    SVG += f'<text x="{x}" y="{y}" fill="grey" font-family="sans-serif" font-size="16">{text}</text>'
    s = s + 2
i = 1
while i < 5 * 24 - 1:  # create pressure difference
    x0, y0, x1, y1 = border + i * 8.5, h / 2 - 20 * min(max(north_south_diff[i], -14), 14), border + i * 8.5 + 8.5, h / 2 - 20 * min(max(north_south_diff[i + 1], -14), 14)
    SVG += f'<line x1="{x0:.2f}" y1="{y0:.2f}" x2="{x1:.2f}" y2="{y1:.2f}" stroke="blue" stroke-width="3"/>'
    i = i + 1
text = "Druckdifferenz Locarno - Wald ZH. ICON-CH2. Updated: " + now.strftime("%d/%m/%Y %H:%M") + " CET. Positiv: Südföhn. Negativ: Nordwind"
SVG += f'<text x="10" y="35" fill="grey" font-family="sans-serif" font-size="16">{text}</text>'
SVG += '</svg>'
SVG_file = open(f"{file_location}pressure_diff.svg", "w")
SVG_file.write(SVG)
SVG_file.close()
print ("Pressure diagram generated", now.isoformat())

################################
# create thermal-low-data
################################
low_data = thermal_low(temperature[:,79,:], temperature[:,60,:], altitude[:,79,:], altitude[:,60,:], radiation, locations.start_height)
# write thermal-low-string
final_string = low_data.html_string
file = open(f"{file_location}thermal_low.txt", "w")
file.write(final_string)
print("Thermal low: ", final_string)