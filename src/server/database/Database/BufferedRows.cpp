/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "QueryResult.h"
#include "Errors.h"

namespace
{
    uint64 CountRows(BufferedRows const& rows)
    {
        ASSERT(!rows.Columns.empty() && rows.Values.size() % rows.Columns.size() == 0);
        return rows.Values.size() / rows.Columns.size();
    }
}

ResultSet::ResultSet(BufferedRows rows) :
    _rowCount(CountRows(rows)), _currentRow(new Field[rows.Columns.size()]), _fieldCount(rows.Columns.size()),
    _buffer(std::make_unique<BufferedRows>(std::move(rows))), _result(nullptr), _fields(nullptr)
{
    for (uint32 i = 0; i < _fieldCount; ++i)
        _currentRow[i].SetMetadata(&_buffer->Columns[i]);
}

PreparedResultSet::PreparedResultSet(BufferedRows rows) :
    m_rowCount(CountRows(rows)), m_rowPosition(0), m_fieldCount(rows.Columns.size()),
    _buffer(std::make_unique<BufferedRows>(std::move(rows))), m_rBind(nullptr), m_stmt(nullptr), m_metadataResult(nullptr)
{
    m_rows.resize(_buffer->Values.size());
    for (std::size_t i = 0; i < m_rows.size(); ++i)
    {
        auto const& cell = _buffer->Values[i];
        m_rows[i].SetMetadata(&_buffer->Columns[i % m_fieldCount]);
        m_rows[i].SetStructuredValue(cell ? cell->data() : nullptr, cell ? cell->size() : 0);
    }
}
