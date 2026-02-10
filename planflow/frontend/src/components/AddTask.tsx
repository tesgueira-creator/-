/**
 * AddTask Component
 * Form for creating new tasks
 */
import React, { useState } from 'react';
import { TaskCreate } from '../types/task';

interface AddTaskProps {
  onAdd: (task: TaskCreate) => void;
}

const AddTask: React.FC<AddTaskProps> = ({ onAdd }) => {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState<'low' | 'medium' | 'high'>('medium');
  const [isExpanded, setIsExpanded] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!title.trim()) {
      alert('Por favor, insere um título para a tarefa!');
      return;
    }

    onAdd({
      title: title.trim(),
      description: description.trim() || undefined,
      priority,
      completed: false,
    });

    // Reset form
    setTitle('');
    setDescription('');
    setPriority('medium');
    setIsExpanded(false);
  };

  return (
    <div
      style={{
        backgroundColor: '#fff',
        padding: '1.5rem',
        borderRadius: '8px',
        border: '2px solid #2196F3',
        marginBottom: '2rem',
      }}
    >
      <h2 style={{ margin: '0 0 1rem 0', color: '#2196F3' }}>
        ➕ Nova Tarefa
      </h2>

      <form onSubmit={handleSubmit}>
        {/* Title input */}
        <input
          type="text"
          placeholder="O que precisas fazer?"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          style={{
            width: '100%',
            padding: '0.75rem',
            fontSize: '1rem',
            border: '1px solid #ddd',
            borderRadius: '4px',
            marginBottom: '0.5rem',
            boxSizing: 'border-box',
          }}
        />

        {/* Toggle details button */}
        <button
          type="button"
          onClick={() => setIsExpanded(!isExpanded)}
          style={{
            padding: '0.5rem 1rem',
            backgroundColor: '#f5f5f5',
            border: '1px solid #ddd',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '0.9rem',
            marginBottom: '0.5rem',
          }}
        >
          {isExpanded ? '⬆️ Menos detalhes' : '⬇️ Mais detalhes'}
        </button>

        {/* Expanded details */}
        {isExpanded && (
          <div style={{ marginTop: '1rem' }}>
            {/* Description */}
            <textarea
              placeholder="Descrição (opcional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              style={{
                width: '100%',
                padding: '0.75rem',
                fontSize: '1rem',
                border: '1px solid #ddd',
                borderRadius: '4px',
                marginBottom: '0.5rem',
                boxSizing: 'border-box',
                resize: 'vertical',
              }}
            />

            {/* Priority selector */}
            <div style={{ marginBottom: '1rem' }}>
              <label style={{ display: 'block', marginBottom: '0.5rem', fontWeight: 'bold' }}>
                Prioridade:
              </label>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                {(['low', 'medium', 'high'] as const).map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setPriority(p)}
                    style={{
                      padding: '0.5rem 1rem',
                      backgroundColor: priority === p ? '#2196F3' : '#f5f5f5',
                      color: priority === p ? 'white' : '#333',
                      border: '1px solid #ddd',
                      borderRadius: '4px',
                      cursor: 'pointer',
                      fontSize: '0.9rem',
                    }}
                  >
                    {p === 'low' ? '🟢 Baixa' : p === 'medium' ? '🟡 Média' : '🔴 Alta'}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Submit button */}
        <button
          type="submit"
          style={{
            width: '100%',
            padding: '1rem',
            backgroundColor: '#2196F3',
            color: 'white',
            border: 'none',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '1rem',
            fontWeight: 'bold',
            marginTop: '0.5rem',
          }}
        >
          ✅ Adicionar Tarefa
        </button>
      </form>
    </div>
  );
};

export default AddTask;
