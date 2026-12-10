#!/bin/bash
# clean up the big logfile
LOG_FILE="/home/meteoman/icon_ch2/cron_log.log"

# Delete the log file if it exists (-f ignores errors if it's already gone)
rm -f "$LOG_FILE"

# Reboot the Raspberry Pi
/usr/sbin/reboot