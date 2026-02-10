/**
 * PlanFlow - Main Application Component
 * A tua vida num só lugar
 */
import { useState, useEffect } from 'react';
import './App.css';
import { Task, TaskCreate, TaskFilter } from './types/task';
import { taskAPI } from './services/api';
import AddTask from './components/AddTask';
import TaskList from './components/TaskList';
import FilterButtons from './components/FilterButtons';

function App() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<TaskFilter>('all');
  const [isOnline, setIsOnline] = useState(true);

  // Load tasks from backend
  useEffect(() => {
    loadTasks();
  }, []);

  // Check if backend is online
  useEffect(() => {
    const checkConnection = async () => {
      try {
        await taskAPI.getAll();
        setIsOnline(true);
      } catch {
        setIsOnline(false);
      }
    };
    checkConnection();
  }, []);

  const loadTasks = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await taskAPI.getAll();
      setTasks(data);
      setIsOnline(true);
    } catch (err) {
      setError('Erro ao carregar tarefas. Verifica se o backend está a correr!');
      setIsOnline(false);
      console.error('Error loading tasks:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleAddTask = async (newTask: TaskCreate) => {
    try {
      const createdTask = await taskAPI.create(newTask);
      setTasks([createdTask, ...tasks]);
      setIsOnline(true);
    } catch (err) {
      alert('Erro ao adicionar tarefa. Verifica a conexão com o backend!');
      console.error('Error creating task:', err);
    }
  };

  const handleToggleTask = async (id: number) => {
    try {
      const updatedTask = await taskAPI.toggleComplete(id);
      setTasks(tasks.map((task) => (task.id === id ? updatedTask : task)));
      setIsOnline(true);
    } catch (err) {
      alert('Erro ao atualizar tarefa!');
      console.error('Error toggling task:', err);
    }
  };

  const handleDeleteTask = async (id: number) => {
    if (!confirm('Tens a certeza que queres eliminar esta tarefa?')) {
      return;
    }

    try {
      await taskAPI.delete(id);
      setTasks(tasks.filter((task) => task.id !== id));
      setIsOnline(true);
    } catch (err) {
      alert('Erro ao eliminar tarefa!');
      console.error('Error deleting task:', err);
    }
  };

  // Calculate task counts
  const taskCounts = {
    all: tasks.length,
    active: tasks.filter((t) => !t.completed).length,
    completed: tasks.filter((t) => t.completed).length,
  };

  return (
    <div className="app-container">
      {/* Header */}
      <header className="app-header">
        <h1>
          🚀 PlanFlow
        </h1>
        <p style={{ margin: 0, fontSize: '1rem' }}>
          A tua vida num só lugar
        </p>

        {/* Connection status */}
        <div
          style={{
            marginTop: '0.5rem',
            padding: '0.5rem 1rem',
            backgroundColor: isOnline ? '#4caf50' : '#f44336',
            color: 'white',
            borderRadius: '20px',
            fontSize: '0.9rem',
            display: 'inline-block',
          }}
        >
          {isOnline ? '🟢 Backend Online' : '🔴 Backend Offline'}
        </div>
      </header>

      <main className="app-main">
        {/* Loading state */}
        {loading && (
          <div style={{ textAlign: 'center', padding: '2rem' }}>
            <div className="spinner"></div>
            <p>A carregar tarefas...</p>
          </div>
        )}

        {/* Error state */}
        {error && !loading && (
          <div
            style={{
              backgroundColor: '#ffebee',
              color: '#c62828',
              padding: '1rem',
              borderRadius: '8px',
              marginBottom: '1rem',
              border: '2px solid #ef5350',
            }}
          >
            <strong>❌ {error}</strong>
            <br />
            <button
              onClick={loadTasks}
              style={{
                marginTop: '0.5rem',
                padding: '0.5rem 1rem',
                backgroundColor: '#c62828',
                color: 'white',
                border: 'none',
                borderRadius: '4px',
                cursor: 'pointer',
              }}
            >
              🔄 Tentar novamente
            </button>
          </div>
        )}

        {/* Main content */}
        {!loading && !error && (
          <>
            {/* Add task form */}
            <AddTask onAdd={handleAddTask} />

            {/* Task statistics */}
            <div
              style={{
                display: 'flex',
                gap: '1rem',
                marginBottom: '1.5rem',
                flexWrap: 'wrap',
              }}
            >
              <div className="stat-card">
                <div className="stat-value">{taskCounts.all}</div>
                <div className="stat-label">Total</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{taskCounts.active}</div>
                <div className="stat-label">Ativas</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">{taskCounts.completed}</div>
                <div className="stat-label">Concluídas</div>
              </div>
              <div className="stat-card">
                <div className="stat-value">
                  {taskCounts.all > 0
                    ? Math.round((taskCounts.completed / taskCounts.all) * 100)
                    : 0}
                  %
                </div>
                <div className="stat-label">Progresso</div>
              </div>
            </div>

            {/* Filter buttons */}
            <FilterButtons
              currentFilter={filter}
              onFilterChange={setFilter}
              counts={taskCounts}
            />

            {/* Task list */}
            <TaskList
              tasks={tasks}
              filter={filter}
              onToggle={handleToggleTask}
              onDelete={handleDeleteTask}
            />
          </>
        )}
      </main>

      {/* Footer */}
      <footer className="app-footer">
        <p>
          Desenvolvido com ❤️ | PlanFlow v1.0.0 | PWA Ready 📱
        </p>
      </footer>
    </div>
  );
}

export default App;
