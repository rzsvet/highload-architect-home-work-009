import requests
import time
import argparse
import uuid

# Обращаемся к nginx (порт 80)
BASE_URL = "http://localhost:8000"

def main():
    parser = argparse.ArgumentParser(description="Client for Clustered Task Service")
    parser.add_argument("--limit", type=int, default=10, help="Number of tasks to generate")
    args = parser.parse_args()

    limit = args.limit
    print(f"--- Starting client. Generating {limit} tasks via Nginx ---")

    # Для теста кластера отправим все задачи быстро (burst)
    # чтобы они распределились между двумя сервисами
    tasks_to_monitor = []

    # 1. Отправляем задачи пачкой
    print("Submitting tasks...")
    for i in range(limit):
        current_uuid = str(uuid.uuid4())
        try:
            # Отправляем асинхронно (не ждем обработки, только создания записи)
            response = requests.post(f"{BASE_URL}/tasks/", json={"task_uuid": current_uuid})
            if response.status_code == 200:
                tasks_to_monitor.append(current_uuid)
                print(f"[Client] Sent task: {current_uuid}")
            else:
                print(f"Error: {response.text}")
        except Exception as e:
            print(f"Connection error: {e}")

    # 2. Мониторинг
    print(f"\nMonitoring {len(tasks_to_monitor)} tasks...")
    completed_tasks = set()
    
    start_time = time.time()
    
    while len(completed_tasks) < len(tasks_to_monitor):
        time.sleep(0.5)
        
        # Проверяем каждую задачу (в реальности лучше batch endpoint, но для демо сойдет)
        for task_uuid in tasks_to_monitor:
            if task_uuid in completed_tasks:
                continue
            
            try:
                resp = requests.get(f"{BASE_URL}/tasks/{task_uuid}")
                if resp.status_code == 200:
                    status = resp.json()['status']
                    if status == "completed":
                        completed_tasks.add(task_uuid)
            except:
                pass
                
        print(f"[Client] Progress: {len(completed_tasks)}/{len(tasks_to_monitor)}")

    total_time = time.time() - start_time
    print(f"\nAll tasks done. Total time: {total_time:.2f}s")

if __name__ == "__main__":
    main()