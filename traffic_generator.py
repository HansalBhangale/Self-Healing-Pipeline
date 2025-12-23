import asyncio
import httpx
import random
import time
from collections import defaultdict

# The ports we mapped in docker-compose.yml
TOWERS = ["http://localhost:8001", "http://localhost:8002", "http://localhost:8003"]

# Color codes for terminal output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

async def send_request(client, tower_url, timeout=5.0):
    """Sends a single request and records the result."""
    try:
        start_time = time.perf_counter()
        response = await client.get(
            f"{tower_url}/process",
            timeout=timeout  # Add timeout to catch hanging servers
        )
        latency = time.perf_counter() - start_time
        
        # Parse response
        try:
            data = response.json()
            status = data.get("status", "unknown")
        except:
            status = "unknown"
        
        return {
            "status_code": response.status_code,
            "latency": latency,
            "tower": tower_url,
            "status": status
        }
    except httpx.TimeoutException:
        return {
            "status_code": "TIMEOUT",
            "latency": timeout,
            "tower": tower_url,
            "status": "timeout"
        }
    except Exception as e:
        return {
            "status_code": "ERROR",
            "latency": 0,
            "tower": tower_url,
            "status": f"error: {str(e)}"
        }

async def simulate_wave(mode="normal", wave_num=1):
    """Simulates a wave of users hitting the towers."""
    # Normal mode = 5-10 users; Spike mode = 50-100 users
    if mode == "normal":
        num_users = random.randint(5, 10)
    elif mode == "spike":
        num_users = random.randint(50, 100)
    else:  # extreme
        num_users = random.randint(100, 150)
    
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.RESET}")
    print(f"{Colors.BOLD}🚀 Wave #{wave_num} - {mode.upper()} MODE: {num_users} concurrent users{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*80}{Colors.RESET}")
    
    async with httpx.AsyncClient() as client:
        tasks = []
        for _ in range(num_users):
            # Pick a random tower to hit
            target = random.choice(TOWERS)
            tasks.append(send_request(client, target))
        
        results = await asyncio.gather(*tasks)
        
        # Analyze results
        stats = defaultdict(int)
        latencies = []
        errors_by_type = defaultdict(int)
        
        for result in results:
            code = result["status_code"]
            stats[code] += 1
            
            if code == 200:
                latencies.append(result["latency"])
            else:
                # Track error types
                status = result.get("status", "unknown")
                errors_by_type[status] += 1
        
        # Display results
        total = len(results)
        success_count = stats[200]
        error_count = total - success_count
        
        print(f"\n{Colors.BOLD}📊 RESULTS:{Colors.RESET}")
        print(f"  Total Requests: {total}")
        
        if success_count > 0:
            avg_lat = sum(latencies) / len(latencies)
            max_lat = max(latencies)
            print(f"  {Colors.GREEN}✅ Success: {success_count} ({success_count/total*100:.1f}%){Colors.RESET}")
            print(f"     Avg Latency: {avg_lat:.3f}s | Max Latency: {max_lat:.3f}s")
        
        if error_count > 0:
            print(f"  {Colors.RED}❌ Failures: {error_count} ({error_count/total*100:.1f}%){Colors.RESET}")
            
            # Show error breakdown
            if stats[503] > 0:
                print(f"     {Colors.RED}💥 503 OVERLOAD: {stats[503]} requests{Colors.RESET}")
            if stats[507] > 0:
                print(f"     {Colors.MAGENTA}🧠 507 OUT OF MEMORY: {stats[507]} requests{Colors.RESET}")
            if stats[500] > 0:
                print(f"     {Colors.YELLOW}⚠️  500 INTERNAL ERROR: {stats[500]} requests{Colors.RESET}")
            if stats[429] > 0:
                print(f"     {Colors.BLUE}🛑 429 THROTTLED (AI): {stats[429]} requests{Colors.RESET}")
            if stats.get("TIMEOUT", 0) > 0:
                print(f"     {Colors.RED}⏱️  TIMEOUT: {stats['TIMEOUT']} requests{Colors.RESET}")
            if stats.get("ERROR", 0) > 0:
                print(f"     {Colors.RED}🔥 CONNECTION ERROR: {stats['ERROR']} requests{Colors.RESET}")
        
        # Health check after wave
        print(f"\n{Colors.BOLD}🏥 TOWER HEALTH CHECK:{Colors.RESET}")
        for tower in TOWERS:
            try:
                async with httpx.AsyncClient() as client:
                    health = await client.get(f"{tower}/health", timeout=2.0)
                    data = health.json()
                    status = data.get("status", "UNKNOWN")
                    load = data.get("current_load", 0)
                    memory = data.get("memory_mb", 0)
                    error_rate = data.get("error_rate", 0)
                    
                    # Color code based on status
                    if status == "HEALTHY":
                        color = Colors.GREEN
                    elif status == "WARNING":
                        color = Colors.YELLOW
                    elif status == "DEGRADED":
                        color = Colors.MAGENTA
                    else:
                        color = Colors.RED
                    
                    tower_name = data.get("tower", tower)
                    print(f"  {color}{tower_name}: {status}{Colors.RESET} | Load: {load} | Memory: {memory:.1f}MB | Error Rate: {error_rate:.1f}%")
            except Exception as e:
                print(f"  {Colors.RED}{tower}: UNREACHABLE ❌{Colors.RESET}")

async def main():
    print(f"{Colors.BOLD}{Colors.CYAN}")
    print("="*80)
    print("🌐 TRAFFIC GENERATOR - Project Aegis")
    print("="*80)
    print(f"{Colors.RESET}")
    print(f"Targeting 3 Edge Towers:")
    for tower in TOWERS:
        print(f"  • {tower}")
    print()
    
    wave_counter = 0
    
    try:
        while True:
            # 1. Run 3 normal waves
            for i in range(3):
                wave_counter += 1
                await simulate_wave(mode="normal", wave_num=wave_counter)
                await asyncio.sleep(3)
            
            # 2. Trigger a sudden Spike (THIS IS WHERE CRASHES HAPPEN!)
            wave_counter += 1
            print(f"\n{Colors.BOLD}{Colors.RED}⚡ TRIGGERING REQUEST SPIKE! ⚡{Colors.RESET}")
            await simulate_wave(mode="spike", wave_num=wave_counter)
            await asyncio.sleep(5)  # Give servers time to recover
            
            # 3. Optional: Extreme spike every 5th cycle
            if wave_counter % 20 == 0:
                wave_counter += 1
                print(f"\n{Colors.BOLD}{Colors.RED}🔥 EXTREME LOAD TEST! 🔥{Colors.RESET}")
                await simulate_wave(mode="extreme", wave_num=wave_counter)
                await asyncio.sleep(10)
    
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}🛑 Traffic generator stopped by user{Colors.RESET}")

if __name__ == "__main__":
    asyncio.run(main())