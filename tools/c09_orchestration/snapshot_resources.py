import json, subprocess, time
def run(cmd):
    try:
        p=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
        return (p.stdout or '')+(p.stderr or '')
    except Exception as e: return 'ERR:'+str(e)
out={'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
ps = r'''$os=Get-CimInstance Win32_OperatingSystem; $cpu=Get-CimInstance Win32_Processor; $disk=Get-PSDrive C; $uls=@(Get-Process | Where-Object {$_.ProcessName -match 'UnrealEditor|opencode|python' } | Select-Object Id,ProcessName,@{n='WS_MB';e={[math]::Round($_.WorkingSet64/1MB,1)}},@{n='CPUs';e={[math]::Round($_.CPU,1)}}); [pscustomobject]@{total_ram_mb=[math]::Round($os.TotalVisibleMemorySize/1024,0); free_ram_mb=[math]::Round($os.FreePhysicalMemory/1024,0); cpu_load_pct=($cpu|Measure-Object LoadPercentage -Average).Average; disk_free_gb=[math]::Round($disk.Free/1GB,2); disk_used_gb=[math]::Round($disk.Used/1GB,2); procs=$uls} | ConvertTo-Json -Depth 5'''
r=subprocess.run(['powershell','-NoProfile','-Command',ps],capture_output=True,text=True,timeout=30)
try: out['host']=json.loads(r.stdout)
except Exception: out['host_raw']=r.stdout+r.stderr
nvs=run(['nvidia-smi','--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu','--format=csv,noheader'])
out['gpu']=nvs.strip()
apps=run(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader'])
out['gpu_apps']=apps.strip()
print(json.dumps(out))
