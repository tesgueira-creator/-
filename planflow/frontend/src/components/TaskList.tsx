/**
 * TaskList Component
 * Displays a list of tasks with filtering
 */
import React from 'react';
import { Task, TaskFilter } from '../types/task';
import TaskItem from './TaskItem';

interface TaskListProps {
  tasks: Task[];
  filter: TaskFilter;
  onToggle: (id: number) => void;
  onDelete: (id: number) => void;
  onEdit?: (task: Task) => void;
}

const TaskList: React.FC<TaskListProps> = ({ tasks, filter, onToggle, onDelete, onEdit }) => {
  // Filter tasks based on current filter
  const filteredTasks = tasks.filter((task) => {
    if (filter === 'active') return !task.completed;
    if (filter === 'completed') return task.completed;
    return true; // 'all'
  });

  // Sort tasks: incomplete first, then by priority (high > medium > low)
  const sortedTasks = [...filteredTasks].sort((a, b) => {
    // First, sort by completion status
    if (a.completed !== b.completed) {
      return a.completed ? 1 : -1;
    }

    // Then by priority
    const priorityOrder = { high: 3, medium: 2, low: 1 };
    return priorityOrder[b.priority] - priorityOrder[a.priority];
  });

  if (sortedTasks.length === 0) {
    return (
      <div
        style={{
          textAlign: 'center',
          padding: '3rem',
          backgroundColor: '#f9f9f9',
          borderRadius: '8px',
          border: '2px dashed #ddd',
        }}
      >
        <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>
          {filter === 'completed' ? '🎯' : filter === 'active' ? '📝' : '📋'}
        </div>
        <h3 style={{ margin: 0, color: '#666' }}>
          {filter === 'completed'
            ? 'Nenhuma tarefa concluída ainda!'
            : filter === 'active'
            ? 'Nenhuma tarefa ativa. Óptimo trabalho! 🎉'
            : 'Nenhuma tarefa. Adiciona a tua primeira tarefa acima! ⬆️'}
        </h3>
      </div>
    );
  }

  return (
    <div>
      {sortedTasks.map((task) => (
        <TaskItem
          key={task.id}
          task={task}
          onToggle={onToggle}
          onDelete={onDelete}
          onEdit={onEdit}
        />
      ))}
    </div>
  );
};

export default TaskList;
