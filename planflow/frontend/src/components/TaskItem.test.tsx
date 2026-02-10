import React from 'react'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom'
import TaskItem from './TaskItem'

const mockTask = {
  id: 1,
  title: 'Test Task',
  description: 'A task for testing',
  completed: false,
  priority: 'low'
}

test('renders task title and description', () => {
  render(
    <TaskItem task={mockTask as any} onToggle={() => {}} onDelete={() => {}} />
  )
  expect(screen.getByText('Test Task')).toBeInTheDocument()
  expect(screen.getByText('A task for testing')).toBeInTheDocument()
})
