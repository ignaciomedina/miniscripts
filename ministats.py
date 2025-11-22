#!/usr/bin/env python3

# ln -sf $HOME/mini-stats/mini_stats.py $HOME/.local/bin/
#
# HYPRLAND SETTINGS:
# windowrulev2 = float, class:(aux.ministats)
# windowrulev2 = move 20 52, class:(aux.ministats)
# windowrulev2 = size 800 600, class:(aux.ministats)
# windowrulev2 = noshadow 1, class:(aux.ministats)
#
# WAYBAR OPTS:
# "on-click": "ghostty --class='aux.ministats' -e $HOME/.local/bin/ministats"


import curses
import psutil
import socket
import time
import datetime
import subprocess
import sys

# Nerd Fonts Icons
ICON_CPU = ""
ICON_RAM = ""
ICON_GPU = "󰢮"
ICON_HDD = ""
ICON_NET = "󰈀"
ICON_UPTIME = "󱑁"
ICON_HOST = "󰒋"
ICON_TEMP = ""
ICON_ARCH = "󰣇"
ICON_DEBIAN = ""
ICON_LINUX = ""
ICON_WIFI = ""
ICON_VPN = "󰖂"

def get_distro_info():
    try:
        with open("/etc/os-release") as f:
            lines = f.readlines()
            info = {}
            for line in lines:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    info[k] = v.strip('"')
            
            distro_id = info.get("ID", "").lower()
            if "arch" in distro_id:
                return ICON_ARCH, "Arch Linux"
            elif "debian" in distro_id:
                return ICON_DEBIAN, "Debian"
            else:
                return ICON_LINUX, info.get("PRETTY_NAME", "Linux")
    except Exception:
        return ICON_LINUX, "Linux"

def get_gpu_stats():
    try:
        # Run nvidia-smi to get utilization and temperature
        result = subprocess.check_output(
            ['nvidia-smi', '--query-gpu=utilization.gpu,temperature.gpu', '--format=csv,noheader,nounits'],
            encoding='utf-8'
        )
        util, temp = result.strip().split(',')
        return int(util), int(temp)
    except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
        return None, None

def get_cpu_temp():
    try:
        temps = psutil.sensors_temperatures()
        # Try to find a reasonable temperature sensor
        # Priority: coretemp (Intel), acpitz (Generic), k10temp (AMD)
        if 'coretemp' in temps:
            return temps['coretemp'][0].current
        elif 'k10temp' in temps:
            return temps['k10temp'][0].current
        elif 'acpitz' in temps:
            return temps['acpitz'][0].current
        
        # Fallback: return the first available if any
        for name, entries in temps.items():
            if entries:
                return entries[0].current
        return None
    except Exception:
        return None

def get_network_info():
    hostname = socket.gethostname()
    net_if_addrs = psutil.net_if_addrs()
    
    wifi_ip = "Disconnected"
    tailscale_ip = "Disconnected"
    tailscale_connected = False
    
    # Find WiFi IP (looking for wlo1, wlan0, etc)
    for interface, addrs in net_if_addrs.items():
        if interface.startswith('wl'): # Common prefix for wireless
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    wifi_ip = addr.address
                    break
    
    # Find Tailscale IP
    if 'tailscale0' in net_if_addrs:
        for addr in net_if_addrs['tailscale0']:
            if addr.family == socket.AF_INET:
                tailscale_ip = addr.address
                tailscale_connected = True
                break
                
    return hostname, wifi_ip, tailscale_ip, tailscale_connected

def draw_bar(stdscr, y, x, width, percentage, color_pair):
    # Draw a progress bar
    bar_width = width - 2 # brackets
    fill_width = int(bar_width * percentage / 100)
    
    stdscr.addstr(y, x, "[")
    stdscr.addstr(y, x + 1, "|" * fill_width, color_pair)
    stdscr.addstr(y, x + 1 + fill_width, " " * (bar_width - fill_width))
    stdscr.addstr(y, x + width - 1, "]")

def main(stdscr):
    # Setup curses
    curses.curs_set(0) # Hide cursor
    curses.start_color()
    curses.use_default_colors()
    
    # Define colors
    curses.init_pair(1, curses.COLOR_CYAN, -1)    # Labels
    curses.init_pair(2, curses.COLOR_GREEN, -1)   # Good/Low
    curses.init_pair(3, curses.COLOR_YELLOW, -1)  # Warning/Medium
    curses.init_pair(4, curses.COLOR_RED, -1)     # Critical/High
    curses.init_pair(5, curses.COLOR_WHITE, -1)   # Text

    distro_icon, distro_name = get_distro_info()

    while True:
        stdscr.clear()
        height, width = stdscr.getmaxyx()
        
        # Gather Data
        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_temp = get_cpu_temp()
        
        ram = psutil.virtual_memory()
        ram_percent = ram.percent
        
        gpu_util, gpu_temp = get_gpu_stats()
        
        disk = psutil.disk_usage('/')
        disk_percent = disk.percent
        disk_free_gb = disk.free / (1024**3)
        disk_used_gb = disk.used / (1024**3)
        
        hostname, wifi_ip, tailscale_ip, tailscale_connected = get_network_info()
        
        boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
        uptime = datetime.datetime.now() - boot_time
        uptime_str = str(uptime).split('.')[0] # Remove microseconds
        
        # Display Data
        row = 1
        col_val = 20
        
        # HOSTNAME
        stdscr.addstr(row, 2, f"{distro_icon}  HOSTNAME:", curses.color_pair(1))
        stdscr.addstr(row, col_val, f"{hostname} ({distro_name})", curses.color_pair(5))
        row += 2
        
        # CPU
        stdscr.addstr(row, 2, f"{ICON_CPU}  CPU Usage:", curses.color_pair(1))
        color = curses.color_pair(2)
        if cpu_percent > 80: color = curses.color_pair(4)
        elif cpu_percent > 50: color = curses.color_pair(3)
        
        stdscr.addstr(row, col_val, f"{cpu_percent}%", color)
        if cpu_temp:
            stdscr.addstr(row, col_val + 8, f"{ICON_TEMP} {cpu_temp}°C", curses.color_pair(5))
        
        draw_bar(stdscr, row+1, 4, 30, cpu_percent, color)
        row += 3
        
        # RAM
        stdscr.addstr(row, 2, f"{ICON_RAM}  RAM Usage:", curses.color_pair(1))
        color = curses.color_pair(2)
        if ram_percent > 80: color = curses.color_pair(4)
        elif ram_percent > 50: color = curses.color_pair(3)
        
        stdscr.addstr(row, col_val, f"{ram_percent}%", color)
        draw_bar(stdscr, row+1, 4, 30, ram_percent, color)
        row += 3
        
        # GPU
        if gpu_util is not None:
            stdscr.addstr(row, 2, f"{ICON_GPU}  GPU Usage:", curses.color_pair(1))
            color = curses.color_pair(2)
            if gpu_util > 80: color = curses.color_pair(4)
            elif gpu_util > 50: color = curses.color_pair(3)
            
            stdscr.addstr(row, col_val, f"{gpu_util}%", color)
            stdscr.addstr(row, col_val + 8, f"{ICON_TEMP} {gpu_temp}°C", curses.color_pair(5))
            draw_bar(stdscr, row+1, 4, 30, gpu_util, color)
        else:
            stdscr.addstr(row, 2, f"{ICON_GPU}  GPU:", curses.color_pair(1))
            stdscr.addstr(row, col_val, "N/A", curses.color_pair(5))
        row += 3
        
        # HDD
        stdscr.addstr(row, 2, f"{ICON_HDD}  Disk (/):", curses.color_pair(1))
        stdscr.addstr(row, col_val, f"{disk_percent}% (Used: {disk_used_gb:.1f}GB, Free: {disk_free_gb:.1f}GB)", curses.color_pair(5))
        draw_bar(stdscr, row+1, 4, 30, disk_percent, curses.color_pair(2))
        row += 3

        # NETWORK
        stdscr.addstr(row, 2, f"{ICON_NET}  Network:", curses.color_pair(1))
        stdscr.addstr(row, col_val, f"{ICON_WIFI} WiFi: {wifi_ip}", curses.color_pair(5))
        row += 1
        
        ts_color = curses.color_pair(2) if tailscale_connected else curses.color_pair(4)
        stdscr.addstr(row, col_val, f"{ICON_VPN} Tailscale: {tailscale_ip}", ts_color)
        row += 2
        
        # UPTIME
        stdscr.addstr(row, 2, f"{ICON_UPTIME}  Uptime:", curses.color_pair(1))
        stdscr.addstr(row, col_val, f"{uptime_str}", curses.color_pair(5))
        
        # Footer
        stdscr.addstr(height-2, 2, "Press 'q' to exit", curses.color_pair(5))
        
        stdscr.refresh()
        
        # Input handling
        stdscr.timeout(1000) # Refresh every 1s
        k = stdscr.getch()
        if k == ord('q'):
            break

if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
