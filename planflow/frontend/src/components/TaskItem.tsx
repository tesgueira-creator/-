/**
 * TaskItem Component
 * Displays a single task with actions
 */
import React from 'react';
import { Task } from '../types/task';

interface TaskItemProps {
  task: Task;
  onToggle: (id: number) => void;
  onDelete: (id: number) => void;
  onEdit?: (task: Task) => void;
}

const TaskItem: React.FC<TaskItemProps> = ({ task, onToggle, onDelete, onEdit }) => {
  const priorityEmojis = {
    low: '🟢',
    medium: '🟡',
    high: '🔴',
  };

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        padding: '1rem',
        marginBottom: '0.5rem',
        backgroundColor: task.completed ? '#f5f5f5' : '#ffffff',
        border: '1px solid #e0e0e0',
        borderRadius: '8px',
        transition: 'all 0.2s ease',
      }}
    >
      {/* Checkbox */}
      <input
        type="checkbox"
        checked={task.completed}
        onChange={() => onToggle(task.id)}
        style={{
          width: '20px',
          height: '20px',
          marginRight: '1rem',
          cursor: 'pointer',
        }}
      />

      {/* Task content */}
      <div style={{ flex: 1 }}>
        <h3
          style={{
            margin: '0 0 0.25rem 0',
            fontSize: '1.1rem',
            textDecoration: task.completed ? 'line-through' : 'none',
            color: task.completed ? '#999' : '#333',
          }}
        >
          {task.title}
        </h3>
        {task.description && (
          <p
            style={{
              margin: 0,
              fontSize: '0.9rem',
              color: '#666',
            }}
          >
            {task.description}
          </p>
        )}
        <div style={{ marginTop: '0.25rem', fontSize: '0.8rem', color: '#999' }}>
          {priorityEmojis[task.priority]} {task.priority.toUpperCase()}
        </div>
      </div>

      {/* Action buttons */}
      <div style={{ display: 'flex', gap: '0.5rem' }}>
        {onEdit && (
          <button
            onClick={() => onEdit(task)}
            style={{
              padding: '0.5rem 1rem',
              backgroundColor: '#2196F3',
              color: 'white',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontSize: '0.9rem',
            }}
          >
            ✏️ Editar
          </button>
        )}
        <button
          onClick={() => onDelete(task.id)}
          style={{
            padding: '0.5rem 1rem',
            backgroundColor: '#f44336',
            color: 'white',
            border: 'none',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '0.9rem',
          }}
        >
          🗑️ Eliminar
        </button>
      </div>
    </div>
  );
};

export default TaskItem;
