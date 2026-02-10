/**
 * FilterButtons Component
 * Buttons to filter tasks by status
 */
import React from 'react';
import { TaskFilter } from '../types/task';

interface FilterButtonsProps {
  currentFilter: TaskFilter;
  onFilterChange: (filter: TaskFilter) => void;
  counts: {
    all: number;
    active: number;
    completed: number;
  };
}

const FilterButtons: React.FC<FilterButtonsProps> = ({ currentFilter, onFilterChange, counts }) => {
  const filters: { key: TaskFilter; label: string; emoji: string }[] = [
    { key: 'all', label: 'Todas', emoji: '📋' },
    { key: 'active', label: 'Ativas', emoji: '⏳' },
    { key: 'completed', label: 'Concluídas', emoji: '✅' },
  ];

  return (
    <div
      style={{
        display: 'flex',
        gap: '0.5rem',
        marginBottom: '1.5rem',
        flexWrap: 'wrap',
      }}
    >
      {filters.map(({ key, label, emoji }) => (
        <button
          key={key}
          onClick={() => onFilterChange(key)}
          style={{
            padding: '0.75rem 1.5rem',
            backgroundColor: currentFilter === key ? '#2196F3' : '#f5f5f5',
            color: currentFilter === key ? 'white' : '#333',
            border: currentFilter === key ? '2px solid #1976D2' : '1px solid #ddd',
            borderRadius: '20px',
            cursor: 'pointer',
            fontSize: '1rem',
            fontWeight: currentFilter === key ? 'bold' : 'normal',
            transition: 'all 0.2s ease',
          }}
        >
          {emoji} {label} ({counts[key]})
        </button>
      ))}
    </div>
  );
};

export default FilterButtons;
